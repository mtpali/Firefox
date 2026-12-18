#!/usr/bin/env bash
# Real generated audio and video segments. No account, website or personal audio needed.
set -euo pipefail
: "${FENIX_TREE:?set FENIX_TREE}" "${DEPS:?set DEPS}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
classes="$DEPS/gradle-dist/lib"
compiler="$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar"
cp="$classes/kotlin-stdlib-2.4.21.jar"
src="$FENIX_TREE/mobile/android/android-components/components/feature/downloads/src/main/java/mozilla/components/feature/downloads"
cd "$work"
ffmpeg -v error -f lavfi -i 'sine=frequency=330:duration=4' -c:a aac -f hls -hls_time 1 -hls_segment_type fmp4 audio.m3u8
ffmpeg -v error -f lavfi -i 'testsrc2=size=128x72:rate=15:duration=4' -f lavfi -i 'sine=frequency=440:duration=4' -c:a aac -c:v libx264 -threads 1 -g 15 -f hls -hls_time 1 movie.m3u8
ffmpeg -v error -f lavfi -i 'sine=frequency=500:duration=4' -c:a libmp3lame -f segment -segment_time 1 -segment_list song.m3u8 song%d.mp3
ffmpeg -v error -f lavfi -i 'sine=frequency=500:duration=4' -c:a libmp3lame -write_xing 0 -id3v2_version 0 reference.mp3
cat > Check.kt <<'KT'
package mozilla.components.feature.downloads
import java.io.File
import java.net.URI
fun main() {
    val base = "https://media.example.org/folder/playlist.m3u8?x=1"
    fun parse(body: String) = MediaSegments.parse(base, body, false)
    for ((name, mime) in listOf("audio" to "audio/mp4", "movie" to "video/mp2t", "song" to "audio/mpeg")) {
        val track = MediaSegments.parse(base, File("$name.m3u8").readText(), name != "movie")
        check(track.mime == mime && track.files.size >= 3)
        val bytes = { uri: URI -> File(uri.path.substringAfterLast('/')).readBytes() }
        var calls = 0
        val stream = track.stream { calls++; bytes(it) }
        check(calls == 0)
        File("$name.result").outputStream().use { out -> stream.use { it.copyTo(out) } }
        check(calls == track.files.size)
        val reference = if (name == "song") File("reference.mp3").readBytes() else track.files.map(bytes).reduce { a,b -> a+b }
        check(File("$name.result").readBytes().contentEquals(reference))
        check(runCatching { track.stream { "<html>error</html>".toByteArray() }.readBytes() }.isFailure)
        val cancelled = track.stream(bytes)
        cancelled.read()
        cancelled.close()
        check(runCatching { cancelled.read() }.isFailure)
        println("$name: ${track.files.size} segments, byte match, error and close verified")
    }
    val start = "#EXTM3U\n#EXTINF:2,\n"
    val end = "\n#EXT-X-ENDLIST"
    val clear = start + "a.ts" + end
    check(parse(clear).files.single().toString() == "https://media.example.org/folder/a.ts")
    for (bad in listOf(start+"a.ts",start+"a.ts\n#EXT-X-KEY:METHOD=AES-128"+end,
        start+"#EXT-X-BYTERANGE:20@1\na.ts"+end, start+"//other.example/a.ts"+end,
        start+"http://media.example.org/a.ts"+end, start+"file:///a.ts"+end,
        start+"https://me:pw@media.example.org/a.ts"+end, start+"a.m3u8"+end,
        "#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=200\na.ts"+end, start+end,
        start+"#EXT-X-DISCONTINUITY\na.ts"+end, start+"//media.example.org:334/a.ts"+end)) {
        check(runCatching { parse(bad) }.isFailure)
    }
    check(runCatching { MediaSegments.readLimited("12345".byteInputStream(),4) }.isFailure)
    println("12 unsupported playlists and oversized input rejected")
}
KT
java -Xmx360m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -cp "$cp" -d "$work" Check.kt "$src/MediaSegments.kt"
java -cp "$cp:$work" mozilla.components.feature.downloads.CheckKt
for kind in audio movie song; do
    ffmpeg -v error -xerror -i "$kind.result" -f null -
    ffprobe -v error -show_entries stream=codec_name -of csv=p=0 "$kind.result" |sort -u
done
echo "3 assembled files decoded"
