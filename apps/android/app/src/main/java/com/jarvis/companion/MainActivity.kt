package com.jarvis.companion

class MainActivity {
    fun pairDevice(deviceId: String, token: String): Boolean {
        return deviceId.isNotBlank() && token.isNotBlank()
    }

    fun triggerEmergencyStop(): String {
        return "EMERGENCY_STOP_SENT"
    }
}
