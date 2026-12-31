package com.jarvis.companion

import java.net.HttpURLConnection
import java.net.URL

/**
 * Lightweight Android 13+ client for J.A.R.V.I.S. FastAPI Gateway.
 * Uses Bearer token auth (store token in Android Keystore EncryptedSharedPreferences).
 */
class JarvisApiClient(
    private val baseUrl: String,
    private val bearerToken: String,
) {
    fun sendMessage(text: String, sessionId: String = "android-main"): String {
        require(baseUrl.startsWith("https://") || baseUrl.startsWith("http://127.0.0.1")) {
            "Use HTTPS (e.g. Tailscale/Cloudflare Tunnel) for remote Android access."
        }
        val safeText = text.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", " ")
        val body = """{"text":"$safeText","session_id":"$sessionId"}"""
        val conn = URL("${baseUrl.trimEnd('/')}/api/v1/chat").openConnection() as HttpURLConnection
        conn.requestMethod = "POST"
        conn.connectTimeout = 8000
        conn.readTimeout = 30000
        conn.setRequestProperty("Content-Type", "application/json")
        conn.setRequestProperty("Authorization", "Bearer $bearerToken")
        conn.doOutput = true
        conn.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
        return conn.inputStream.bufferedReader().use { it.readText() }
    }
}
