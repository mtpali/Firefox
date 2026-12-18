#!/usr/bin/env bash
# Evaluate the shipped Kotlin eligibility decision without the network or a Mozilla account.
set -euo pipefail
: "${FENIX_TREE:?set FENIX_TREE}" "${DEPS:?set DEPS}"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
classes="$DEPS/gradle-dist/lib"
compiler="$DEPS/central/org/jetbrains/kotlin/kotlin-compiler-embeddable/2.4.21/kotlin-compiler-embeddable-2.4.21.jar"
src="$FENIX_TREE/mobile/android/fenix/app/src/main/java/org/mozilla/fenix/ipprotection/store/FenixIPProtectionEligibilityStorage.kt"
cat > "$work/Criteria.kt" <<'KT'
object BuildConfig { var MLS_TOKEN = "" }
data class Region(val home: String)
data class Config(val enabled: Boolean, val allowedRegions: List<String> = listOf("DE"))
enum class EligibilityStatus { Eligible, Ineligible, Unknown, UnsupportedRegion }
fun decide(region: Region?, nimbus: Config, secretOverride: Boolean = false): EligibilityStatus {
KT
sed -n '/^                val status =$/,/^                status$/p' "$src" | sed '$d' >> "$work/Criteria.kt"
cat >> "$work/Criteria.kt" <<'KT'
    return status
}
fun main() {
    val on = Config(true)
    val off = Config(false)
    check(decide(null, on) == EligibilityStatus.Unknown)
    check(decide(Region("XX"), off) == EligibilityStatus.Ineligible)
    check(decide(Region("XX"), on) == EligibilityStatus.Eligible)
    check(decide(Region("DE"), on) == EligibilityStatus.Eligible)
    check(decide(Region("ZZ"), on) == EligibilityStatus.UnsupportedRegion)
    BuildConfig.MLS_TOKEN = "placeholder"
    check(decide(Region("XX"), on) == EligibilityStatus.UnsupportedRegion)
    check(decide(Region("DE"), on) == EligibilityStatus.Eligible)
    println("7 local VPN eligibility scenarios passed. No connection or account tested.")
}
KT
cp="$classes/kotlin-stdlib-2.4.21.jar"
java -Xmx360m -cp "$compiler:$classes/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -cp "$cp" -d "$work/bin" "$work/Criteria.kt"
java -cp "$cp:$work/bin" CriteriaKt
