package com.jarvis.companion

import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/**
 * Android 13+ (API 33) HTTPS client for J.A.R.V.I.S. FastAPI Gateway.
 * Uses Bearer token auth (store tokens in Android Keystore EncryptedSharedPreferences).
 */
class JarvisApiClient(
    private val baseUrl: String,
    private val bearerToken: String,
) {
    private fun validateBaseUrl() {
        require(baseUrl.startsWith("https://") || baseUrl.startsWith("http://127.0.0.1")) {
            "Use HTTPS (e.g. Tailscale/Cloudflare Tunnel) for remote Android access."
        }
    }

    private fun request(method: String, path: String, payload: JSONObject? = null): String {
        validateBaseUrl()
        val conn = URL("${baseUrl.trimEnd('/')}$path").openConnection() as HttpURLConnection
        conn.requestMethod = method
        conn.connectTimeout = 8000
        conn.readTimeout = 30000
        conn.setRequestProperty("Content-Type", "application/json")
        conn.setRequestProperty("Authorization", "Bearer $bearerToken")
        conn.setRequestProperty("X-Requested-With", "JARVIS")
        if (payload != null) {
            conn.doOutput = true
            conn.outputStream.use { it.write(payload.toString().toByteArray(Charsets.UTF_8)) }
        }
        val code = conn.responseCode
        val stream = if (code in 200..299) conn.inputStream else conn.errorStream
        val body = stream?.bufferedReader()?.use { it.readText() } ?: ""
        if (code !in 200..299) {
            throw RuntimeException("HTTP $code: $body")
        }
        return body
    }

    fun sendMessage(text: String, sessionId: String = "android-main"): String {
        val body = JSONObject().put("text", text).put("session_id", sessionId)
        return request("POST", "/api/v1/chat", body)
    }

    fun triggerEmergencyStop(reason: String = "android_owner_stop"): String {
        val body = JSONObject().put("reason", reason)
        return request("POST", "/api/v1/emergency-stop", body)
    }

    fun listMissions(): String = request("GET", "/api/v1/missions")

    fun logout(): String = request("POST", "/api/v1/auth/logout", JSONObject())
}
