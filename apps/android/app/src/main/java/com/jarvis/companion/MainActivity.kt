package com.jarvis.companion

import android.app.Activity
import android.os.Bundle
import android.widget.LinearLayout
import android.widget.TextView

/**
 * Android 13+ (API 33) Companion Activity for J.A.R.V.I.S.
 * Tokens must be persisted only in Android Keystore EncryptedSharedPreferences.
 */
class MainActivity : Activity() {
    private var apiClient: JarvisApiClient? = null
    private var pairedDeviceId: String = ""

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 48, 48, 48)
        }
        layout.addView(TextView(this).apply {
            text = "J.A.R.V.I.S. Companion (Android 13+)"
            textSize = 22f
        })
        layout.addView(TextView(this).apply {
            text = "Pair over HTTPS using your owner token stored in Android Keystore."
            textSize = 14f
        })
        setContentView(layout)
    }

    fun pairDevice(deviceId: String, token: String, baseUrl: String = "https://127.0.0.1:8000"): Boolean {
        if (deviceId.isBlank() || token.isBlank()) return false
        pairedDeviceId = deviceId.trim()
        apiClient = JarvisApiClient(baseUrl = baseUrl, bearerToken = token)
        return true
    }

    fun triggerEmergencyStop(): String {
        val client = apiClient ?: return "NOT_PAIRED"
        return client.triggerEmergencyStop("android_stop:$pairedDeviceId")
    }
}
