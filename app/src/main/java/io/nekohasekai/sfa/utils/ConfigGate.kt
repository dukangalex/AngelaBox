package io.nekohasekai.sfa.utils

import io.nekohasekai.libbox.Libbox
import java.util.concurrent.CancellationException

/**
 * Storage gate for imported / updated / edited profiles, aligned with
 * the startup pipeline (G4). The gate used to check only the
 * sanitize product, but sanitize is a SUBSET of the startup heal
 * (ConfigNormalize.apply): legacy inbound migration, special-outbound
 * migration, missing-reference retargeting, remote rule-set repair and
 * download-client repair all run at startup only. A config the
 * startup pipeline could have fixed was therefore rejected at the
 * door — and for subscription updates the rejection was permanent and
 * explained as a network failure.
 *
 * The gate now asks the same question startup asks: "can this be
 * normalised into something the kernel accepts?" The sanitized
 * content is checked first. Only ordinary configuration errors may
 * enter heal; TLS trust-policy conflicts and unavailable/incompatible
 * native status fail closed without heal. The healed product must also
 * receive a consistent successful typed result before acceptance.
 *
 * What gets STORED is still the sanitized content, unchanged: the
 * heal is deterministic and re-runs at every start, so accepting via
 * the heal does not change what is on disk.
 */
object ConfigGate {

    sealed interface Result {
        /** [healRescued] = the plain sanitize product failed the check
         *  and only the startup heal made it acceptable. */
        data class Accepted(val healRescued: Boolean) : Result

        data class Rejected(val reason: String) : Result
    }

    /** Production import/update/edit path. Must ship with the matching typed kernel API. */
    fun validate(content: String): Result = validateProduction(content, ::libboxCheckDetailed)

    /** Same production path, with only the native boundary replaceable by host tests. */
    internal fun validateProduction(content: String, nativeCall: (String) -> KernelCheckResult?): Result = validateWithStatus(content) { candidate -> readNativeStatus(candidate, nativeCall) }

    /** JNI failures cannot be treated as ordinary invalid config and healed. */
    internal fun readNativeStatus(candidate: String, nativeCall: (String) -> KernelCheckResult?): KernelCheckResult = try {
        nativeCall(candidate) ?: unavailableStatus()
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (_: Exception) {
        unavailableStatus()
    } catch (_: LinkageError) {
        unavailableStatus()
    }

    private fun unavailableStatus() = KernelCheckResult(0, "native_unavailable", "native status unavailable")

    fun libboxCheckDetailed(candidate: String): KernelCheckResult = readNativeStatus(candidate) {
        Libbox.checkConfigDetailed(it)?.let { status ->
            KernelCheckResult(status.version, status.code ?: "", status.message ?: "")
        }
    }

    /**
     * Startup/quarantine oracle error for one typed result: null only on a
     * consistent typed success. Every other status — ordinary invalid,
     * TLS trust-policy conflict, unknown code, or unavailable/inconsistent
     * native status — is a non-null rejection; the returned message is
     * never empty, so an empty-message rejection cannot be misread as
     * acceptance. Policy is never derived from message text.
     */
    internal fun oracleError(result: KernelCheckResult): String? = if (result.isAccepted()) {
        null
    } else {
        result.message.ifEmpty {
            "内核校验未通过（code=${result.code}, version=${result.version}）"
        }
    }

    /** Typed replacement for the legacy text oracle used by BoxService. */
    fun libboxCheckError(candidate: String): String? = oracleError(libboxCheckDetailed(candidate))

    /**
     * [check] returns null when the kernel accepts the candidate, or
     * the kernel's error text. Injected so unit tests do not need
     * libbox; production storage passes the typed entry above.
     */
    fun validate(content: String, check: (String) -> String?): Result {
        val firstError = check(content) ?: return Result.Accepted(healRescued = false)
        val healed = runCatching { ConfigNormalize.heal(content) }.getOrNull()
        if (healed != null && healed.content != content && check(healed.content) == null) {
            return Result.Accepted(healRescued = true)
        }
        return Result.Rejected(readableReason(firstError))
    }

    /** Typed bridge. Never derive [code] from [message]. */
    data class KernelCheckResult(val version: Int, val code: String, val message: String)

    fun validateWithStatus(content: String, check: (String) -> KernelCheckResult): Result {
        val first = check(content)
        if (first.isAccepted()) return Result.Accepted(healRescued = false)
        rejectWithoutHeal(first)?.let { return Result.Rejected(it) }
        val healed = runCatching { ConfigNormalize.heal(content) }.getOrNull()
        if (healed != null && healed.content != content) {
            val second = check(healed.content)
            if (second.isAccepted()) return Result.Accepted(healRescued = true)
            rejectWithoutHeal(second)?.let { return Result.Rejected(it) }
        }
        return Result.Rejected(readableReason(first.message))
    }

    private fun KernelCheckResult.isAccepted(): Boolean = version == 1 && code == "ok" && message.isEmpty()

    private fun rejectWithoutHeal(result: KernelCheckResult): String? {
        if (result.version != 1 || result.message.isEmpty()) return "内核校验结果不完整，已拒绝自动修复；请核对应用与内核版本。"
        return when (result.code) {
            "tls_client_pin_mode" -> "TLS 客户端证书指纹与认证模式不兼容，配置未通过校验。请核对服务端信任策略和客户端证书；不要直接删除指纹。"
            "tls_client_pin_ca_conflict" -> "TLS 客户端证书指纹不能与客户端 CA 证书配置同时使用，配置未通过校验。请核对所需信任策略；不要直接删除任一字段。"
            "tls_reality_client_auth" -> "REALITY 不支持所配置的客户端证书认证，配置未通过校验。请先核对实际信任策略，不要直接删除认证字段。"
            "config_invalid" -> null
            else -> "应用尚不能识别这个内核校验结果，已拒绝自动修复；请核对应用与内核版本。"
        }
    }

    /**
     * Turn a raw kernel check failure into a short, user-readable
     * rejection. Deliberately names the real cause (the content, not
     * the network): the update paths used to misreport exactly this
     * case as "direct connection failed / node cut the connection".
     */
    fun readableReason(checkError: String): String {
        val cleaned = checkError
            .replace(Regex("https?://[^\\s\"'<>]+"), "[链接已隐藏]")
            .trim()
        val brief = cleaned.lineSequence().firstOrNull().orEmpty().take(160)
        return if (brief.isEmpty()) {
            "这份配置有一处当前内核不认的写法，已拒绝，没有改成直连。"
        } else {
            "这份配置有一处当前内核不认的写法，已拒绝，没有改成直连。内核原话：$brief"
        }
    }
}
