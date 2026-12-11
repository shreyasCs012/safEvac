package org.citytwin.mobile

import com.google.gson.Gson
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

class TwinApi {
    private val gson = Gson()

    fun health(baseUrl: String): HealthResponse = HealthParser.parse(get(baseUrl, "/api/health"))
    fun stations(baseUrl: String): StationsResponse = gson.fromJson(get(baseUrl, "/api/assam/stations"), StationsResponse::class.java)
    fun station(baseUrl: String, code: String): StationResponse = gson.fromJson(get(baseUrl, "/api/assam/stations/${segment(code)}"), StationResponse::class.java)
    fun history(baseUrl: String, code: String): HistoryResponse = gson.fromJson(get(baseUrl, "/api/assam/stations/${segment(code)}/history?limit=2000"), HistoryResponse::class.java)
    fun prediction(baseUrl: String, code: String): Map<*, *> = gson.fromJson(get(baseUrl, "/api/assam/stations/${segment(code)}/prediction"), Map::class.java)
    fun modelInfo(baseUrl: String): ModelInfoResponse = gson.fromJson(get(baseUrl, "/api/assam/model-info"), ModelInfoResponse::class.java)
    fun modelFeatures(baseUrl: String): FeatureInventoryResponse = gson.fromJson(get(baseUrl, "/api/assam/models/features"), FeatureInventoryResponse::class.java)
    fun backtest(baseUrl: String, code: String, target: String, from: String, to: String): BacktestResponse {
        val dates = buildString {
            if (from.isNotBlank()) append("&date_from=${segment(from)}")
            if (to.isNotBlank()) append("&date_to=${segment(to)}")
        }
        return gson.fromJson(get(baseUrl, "/api/assam/stations/${segment(code)}/backtest?target=${segment(target)}$dates"), BacktestResponse::class.java)
    }
    fun performance(baseUrl: String, target: String): StationPerformanceResponse = gson.fromJson(
        get(baseUrl, "/api/assam/model-performance?target=${segment(target)}"), StationPerformanceResponse::class.java
    )
    fun simulations(baseUrl: String): SimulationsResponse = gson.fromJson(
        get(baseUrl, "/api/simulations?limit=50&offset=0"), SimulationsResponse::class.java
    )
    fun scenarioTemplate(baseUrl: String): String = get(baseUrl, "/api/assam/scenarios/template")
    fun scenarioExample(baseUrl: String, name: String): ScenarioResponse = gson.fromJson(
        get(baseUrl, "/api/assam/scenarios/examples/${segment(name)}"), ScenarioResponse::class.java
    )
    fun validateScenario(baseUrl: String, csv: String): ScenarioResponse {
        val connection = (URL("${baseUrl.trimEnd('/')}/api/assam/scenarios/validate").openConnection() as HttpURLConnection).apply {
            requestMethod = "POST"
            connectTimeout = 8_000
            readTimeout = 20_000
            doOutput = true
            setRequestProperty("Accept", "application/json")
            setRequestProperty("Content-Type", "text/csv; charset=utf-8")
        }
        try {
            connection.outputStream.use { it.write(csv.toByteArray(Charsets.UTF_8)) }
            val code = connection.responseCode
            val stream = if (code in 200..299) connection.inputStream else connection.errorStream
            val body = stream?.bufferedReader()?.use { it.readText() }.orEmpty()
            if (code !in 200..299) {
                val detail = runCatching { gson.fromJson(body, Map::class.java)?.get("detail")?.toString() }.getOrNull()
                throw ApiFailure(code, detail ?: "Request failed with HTTP $code")
            }
            return gson.fromJson(body, ScenarioResponse::class.java)
        } finally { connection.disconnect() }
    }

    private fun get(baseUrl: String, path: String): String {
        val connection = (URL("${baseUrl.trimEnd('/')}$path").openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 8_000
            readTimeout = 20_000
            setRequestProperty("Accept", "application/json")
        }
        try {
            val code = connection.responseCode
            val stream = if (code in 200..299) connection.inputStream else connection.errorStream
            val body = stream?.bufferedReader()?.use { it.readText() }.orEmpty()
            if (code !in 200..299) {
                val detail = runCatching { gson.fromJson(body, Map::class.java)?.get("detail")?.toString() }.getOrNull()
                throw ApiFailure(code, detail ?: "Request failed with HTTP $code")
            }
            return body
        } finally { connection.disconnect() }
    }

    private fun segment(value: String): String = URLEncoder.encode(value, Charsets.UTF_8.name()).replace("+", "%20")
}
