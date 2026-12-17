#!/usr/bin/env bash
# Local protocol fixture. Test the production stream without Android or remote network traffic.
set -euo pipefail
: "${FENIX_TREE:?path to patched Fenix source}"
: "${DEPS:?path to android-gradle-dependencies}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
classes=$DEPS/gradle-dist/lib
compiler=$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar
cp="$classes/kotlin-stdlib-2.4.21.jar"
src="$FENIX_TREE/mobile/android/android-components/components/feature/downloads/src/main/java/mozilla/components/feature/downloads"
cat >"$work/Local.kt" <<'KT'
package mozilla.components.feature.downloads

import com.sun.net.httpserver.HttpServer
import java.net.HttpURLConnection
import java.net.InetSocketAddress
import java.net.URI
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

fun main() {
    val size = 6 * 1024 * 1024 + 17
    val data = ByteArray(size) { (it % 239).toByte() }
    val tag = "\"demo-v1\""
    for (mode in listOf("valid", "changed", "ignored")) {
        val firstEight = CountDownLatch(8)
        val requests = AtomicInteger()
        val accepted = AtomicInteger()
        val pool = Executors.newFixedThreadPool(8)
        val server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        server.executor = pool
        server.createContext("/file") { exchange ->
            exchange.use { e ->
                val range = e.requestHeaders.getFirst("Range")
                val bytes = range?.removePrefix("bytes=")?.split("-")?.map(String::toInt)
                val from = bytes?.first() ?: 0
                val end = bytes?.last() ?: size - 1
                val length = end - from + 1
                requests.incrementAndGet()
                firstEight.countDown()
                val isRange = range != null
                if (isRange) {
                    check(e.requestHeaders.getFirst("If-Range") == tag)
                    check(firstEight.await(5, TimeUnit.SECONDS))
                    e.responseHeaders.add("Content-Range", "bytes $from-$end/$size")
                }
                e.responseHeaders.add("ETag", if (isRange && mode == "changed") "\"other\"" else tag)
                e.sendResponseHeaders(if (isRange && mode != "ignored") 206 else 200, length.toLong())
                if (isRange && mode != "valid") e.responseBody.write(ByteArray(length))
                else e.responseBody.write(data, from, length)
            }
        }
        server.start()
        try {
            val url = URI("http://127.0.0.1:${server.address.port}/file").toURL()
            url.openStream().use { original ->
                BlackRanges(original, size.toLong(), 8, { true }) { start, end ->
                    val conn = url.openConnection() as HttpURLConnection
                    try {
                        conn.setRequestProperty("Range", "bytes=$start-$end")
                        conn.setRequestProperty("If-Range", tag)
                        conn.readTimeout = 8000
                        conn.inputStream.use {
                            BlackRanges.validated(it, start, end, size.toLong(), conn.responseCode,
                                tag, conn.getHeaderField("ETag"), conn.getHeaderField("Content-Range"))
                        }?.also { accepted.incrementAndGet() }
                    } finally {
                        conn.disconnect()
                    }
                }.use { check(it.readBytes().contentEquals(data)) }
            }
            check(requests.get() == 8)
            check(accepted.get() == if (mode == "valid") 7 else 0)
            println("$mode — eight requests, ${accepted.get()} accepted ranges, $size bytes match")
        } finally {
            server.stop(0)
            pool.shutdownNow()
        }
    }
}
KT
java -Xmx512m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect \
    -cp "$cp" -d "$work" "$work/Local.kt" "$src/BlackTransfer.kt"
java -Dhttp.maxConnections=10 -cp "$cp:$work" mozilla.components.feature.downloads.LocalKt
