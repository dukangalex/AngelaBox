package io.nekohasekai.sfa.utils

import java.io.File
import java.io.FileOutputStream
import java.io.IOException

/**
 * X-3: the one way profile archive files get written.
 *
 * A profile file used to be written two ways: the background worker wrote
 * tmp + fsync + rename, while the foreground update paths used a bare
 * `File.writeText` — a truncate-then-write that leaves a half-written JSON
 * behind if the process dies mid-write, corrupting the profile, and that a
 * concurrent serviceReload can read mid-write. Every writer of a profile's
 * stored config goes through here so the archive is never observable in a
 * partial state.
 */
object ProfileFiles {

    @Throws(IOException::class)
    fun writeAtomically(file: File, content: String) {
        val target = file.absoluteFile
        val parent = target.parentFile ?: throw IOException("配置目录不存在")
        if (!parent.exists() && !parent.mkdirs() && !parent.isDirectory) {
            throw IOException("无法创建配置目录")
        }
        // Each writer owns its temporary file; rename remains in the same directory.
        val tmp = File.createTempFile(".profile-", ".tmp", parent)
        try {
            FileOutputStream(tmp).use { output ->
                output.write(content.toByteArray(Charsets.UTF_8))
                output.fd.sync()
            }
            if (!tmp.renameTo(target)) {
                throw IOException("原子写入配置失败")
            }
        } finally {
            if (tmp.exists()) tmp.delete()
        }
    }
}
