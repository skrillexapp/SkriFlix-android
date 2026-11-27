package org.jellyfin.mobile.utils

import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.FileProvider
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.jellyfin.mobile.BuildConfig
import org.json.JSONObject
import timber.log.Timber
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

object SkriFlixUpdater {
    private val VERSION_ENDPOINTS = listOf(
        "http://10.25.60.16/api/app/skriflix/version",
        "http://portal.skriflix.net/api/app/skriflix/version",
    )

    @Volatile
    private var checkedThisSession = false

    @Volatile
    private var inFlight = false

    data class UpdateInfo(
        val versionCode: Int,
        val versionName: String,
        val sha256: String,
        val downloadUrl: String,
        val mandatory: Boolean,
        val notes: String,
    )

    fun checkForUpdates(activity: AppCompatActivity, force: Boolean = false) {
        if ((!force && checkedThisSession) || inFlight) return
        inFlight = true

        activity.lifecycleScope.launch {
            try {
                val info = withContext(Dispatchers.IO) { fetchLatestInfo() } ?: return@launch
                checkedThisSession = true
                if (info.versionCode <= BuildConfig.VERSION_CODE) return@launch
                if (activity.isFinishing || activity.isDestroyed) return@launch

                showUpdateDialog(activity, info)
            } finally {
                inFlight = false
            }
        }
    }

    private fun fetchLatestInfo(): UpdateInfo? {
        for (endpoint in VERSION_ENDPOINTS) {
            try {
                val url = URL(endpoint)
                val conn = (url.openConnection() as HttpURLConnection).apply {
                    connectTimeout = 4000
                    readTimeout = 4000
                    requestMethod = "GET"
                    setRequestProperty("Accept", "application/json")
                }
                val code = conn.responseCode
                if (code !in 200..299) {
                    conn.disconnect()
                    continue
                }
                val body = conn.inputStream.bufferedReader().use { it.readText() }
                conn.disconnect()

                val json = JSONObject(body)
                val remoteCode = json.optInt("version_code", 0)
                val versionName = json.optString("version_name", "").trim()
                val sha256 = json.optString("sha256", "").trim().lowercase()
                val rawPath = json.optString("download_url", "/api/app/skriflix/apk").trim()
                val mandatory = json.optBoolean("mandatory", false)
                val notes = json.optString("notes", "").trim()

                if (remoteCode <= 0 || versionName.isEmpty() || sha256.length != 64) {
                    continue
                }

                val baseOrigin = "${url.protocol}://${url.authority}"
                val fullDownloadUrl = if (rawPath.startsWith("http://") || rawPath.startsWith("https://")) {
                    rawPath
                } else {
                    baseOrigin + (if (rawPath.startsWith("/")) rawPath else "/$rawPath")
                }

                return UpdateInfo(
                    versionCode = remoteCode,
                    versionName = versionName,
                    sha256 = sha256,
                    downloadUrl = fullDownloadUrl,
                    mandatory = mandatory,
                    notes = notes,
                )
            } catch (e: Exception) {
                Timber.d(e, "SkriFlix update check skipped for %s", endpoint)
            }
        }
        return null
    }

    private fun showUpdateDialog(activity: AppCompatActivity, info: UpdateInfo) {
        val msgBuilder = StringBuilder()
        msgBuilder.append("Hay una nueva versión disponible: SkriFlix v${info.versionName}.\n\n")
        msgBuilder.append("La actualización se descarga directo desde la red local, sin gastar Internet.")
        if (info.notes.isNotEmpty()) {
            msgBuilder.append("\n\nNovedades:\n").append(info.notes)
        }

        val builder = AlertDialog.Builder(activity)
            .setTitle("Actualización disponible")
            .setMessage(msgBuilder.toString())
            .setCancelable(!info.mandatory)
            .setPositiveButton("Actualizar ahora") { _, _ ->
                downloadAndInstall(activity, info)
            }

        if (!info.mandatory) {
            builder.setNegativeButton("Más tarde", null)
        }

        builder.show()
    }

    private fun downloadAndInstall(activity: AppCompatActivity, info: UpdateInfo) {
        val pad = (24 * activity.resources.displayMetrics.density).toInt()
        val container = LinearLayout(activity).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(pad, pad, pad, pad)
        }
        val spinner = ProgressBar(activity)
        val label = TextView(activity).apply {
            text = "Descargando SkriFlix v${info.versionName}..."
            setPadding((16 * activity.resources.displayMetrics.density).toInt(), pad / 3, 0, 0)
        }
        container.addView(spinner)
        container.addView(label)

        val progressDialog = AlertDialog.Builder(activity)
            .setView(container)
            .setCancelable(false)
            .show()

        activity.lifecycleScope.launch {
            val resultFile = withContext(Dispatchers.IO) {
                try {
                    val dir = File(activity.cacheDir, "updates").apply { mkdirs() }
                    val target = File(dir, "SkriFlix-update.apk")
                    if (target.exists()) target.delete()

                    val conn = (URL(info.downloadUrl).openConnection() as HttpURLConnection).apply {
                        connectTimeout = 8000
                        readTimeout = 30000
                        requestMethod = "GET"
                    }
                    if (conn.responseCode !in 200..299) {
                        conn.disconnect()
                        return@withContext null
                    }

                    val digest = MessageDigest.getInstance("SHA-256")
                    conn.inputStream.use { input ->
                        FileOutputStream(target).use { output ->
                            val buf = ByteArray(16384)
                            while (true) {
                                val read = input.read(buf)
                                if (read <= 0) break
                                output.write(buf, 0, read)
                                digest.update(buf, 0, read)
                            }
                            output.flush()
                        }
                    }
                    conn.disconnect()

                    val actualSha = digest.digest().joinToString("") { "%02x".format(it) }
                    if (!actualSha.equals(info.sha256, ignoreCase = true) || target.length() < 1048576L) {
                        target.delete()
                        return@withContext null
                    }
                    target
                } catch (e: Exception) {
                    Timber.e(e, "Failed to download SkriFlix update")
                    null
                }
            }

            if (progressDialog.isShowing) {
                progressDialog.dismiss()
            }
            if (activity.isFinishing || activity.isDestroyed) return@launch

            if (resultFile == null) {
                AlertDialog.Builder(activity)
                    .setTitle("No se pudo actualizar")
                    .setMessage("No fue posible descargar o verificar el archivo de actualización. Verifica tu conexión al Wi-Fi SkriFlix o descárgalo desde el portal.")
                    .setPositiveButton("Aceptar", null)
                    .show()
                return@launch
            }

            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !activity.packageManager.canRequestPackageInstalls()) {
                AlertDialog.Builder(activity)
                    .setTitle("Permiso necesario")
                    .setMessage("Para instalar actualizaciones locales, habilita \"Permitir desde esta fuente\" para SkriFlix y vuelve a intentar.")
                    .setPositiveButton("Abrir ajustes") { _, _ ->
                        val permIntent = Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES).apply {
                            data = Uri.parse("package:${activity.packageName}")
                        }
                        activity.startActivity(permIntent)
                    }
                    .setNegativeButton("Cancelar", null)
                    .show()
                return@launch
            }

            val apkUri = FileProvider.getUriForFile(
                activity,
                "${activity.packageName}.apk-updater",
                resultFile,
            )
            val installIntent = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(apkUri, "application/vnd.android.package-archive")
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            activity.startActivity(installIntent)
        }
    }
}
