package org.citytwin.mobile

import android.app.Application
import android.net.Uri
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class TwinViewModel(application: Application) : AndroidViewModel(application) {
    private val preferences = application.getSharedPreferences("connection", 0)
    private val api = TwinApi()

    var baseUrl: String by mutableStateOf(
        preferences.getString("base_url", null) ?: BuildConfig.BACKEND_BASE_URL
    )
        private set
    var connection: ConnectionState by mutableStateOf(if (baseUrl.isBlank()) ConnectionState.NotConfigured else ConnectionState.Loading)
        private set
    var message: String? by mutableStateOf(null)
        private set
    var stations: LoadState<List<AssamStation>> by mutableStateOf(LoadState.NotLoaded)
        private set
    var selectedCode: String by mutableStateOf("")
        private set
    var selectedStation: LoadState<AssamStation> by mutableStateOf(LoadState.NotLoaded)
        private set
    var history: LoadState<HistoryResponse> by mutableStateOf(LoadState.NotLoaded)
        private set
    var prediction: LoadState<Map<*, *>> by mutableStateOf(LoadState.NotLoaded)
        private set
    var modelInfo: LoadState<ModelInfoResponse> by mutableStateOf(LoadState.NotLoaded)
        private set
    var modelFeatures: LoadState<FeatureInventoryResponse> by mutableStateOf(LoadState.NotLoaded)
        private set
    var scenarioTemplate: LoadState<String> by mutableStateOf(LoadState.NotLoaded)
        private set
    var scenario: LoadState<ScenarioResponse> by mutableStateOf(LoadState.NotLoaded)
        private set
    var scenarioValidation: LoadState<ScenarioResponse> by mutableStateOf(LoadState.NotLoaded)
        private set
    var backtest: LoadState<BacktestResponse> by mutableStateOf(LoadState.NotLoaded)
        private set
    var performance: LoadState<StationPerformanceResponse> by mutableStateOf(LoadState.NotLoaded)
        private set
    var simulations: LoadState<SimulationsResponse> by mutableStateOf(LoadState.NotLoaded)
        private set

    init { if (baseUrl.isNotBlank()) refreshAll() }

    fun saveBaseUrl(candidate: String) {
        val trimmed = candidate.trim().trimEnd('/')
        val uri = runCatching { Uri.parse(trimmed) }.getOrNull()
        val allowedScheme = uri?.scheme == "https" || (BuildConfig.ALLOW_CLEARTEXT_HTTP && uri?.scheme == "http")
        if (uri == null || !allowedScheme || uri.host.isNullOrBlank() || uri.userInfo != null || uri.path !in listOf("", "/")) {
            message = if (BuildConfig.ALLOW_CLEARTEXT_HTTP) {
                "Enter a valid backend origin (HTTP is enabled for this debug build)."
            } else {
                "Enter the private HTTPS origin printed by Tailscale Serve."
            }
            return
        }
        baseUrl = trimmed
        preferences.edit().putString("base_url", trimmed).apply()
        message = null
        refreshAll()
    }

    fun refreshAll() {
        if (baseUrl.isBlank()) {
            connection = ConnectionState.NotConfigured
            return
        }
        connection = ConnectionState.Loading
        viewModelScope.launch {
            connection = try {
                ConnectionState.Connected(withContext(Dispatchers.IO) { api.health(baseUrl) })
            } catch (_: java.net.UnknownHostException) {
                ConnectionState.Offline
            } catch (_: java.net.ConnectException) {
                ConnectionState.Offline
            } catch (_: java.net.SocketTimeoutException) {
                ConnectionState.Offline
            } catch (error: Exception) {
                ConnectionState.Error(error.message ?: "Could not reach the API")
            }
        }
        loadStations()
        loadModelInfo()
        loadModelFeatures()
        loadSimulations()
    }

    fun selectStation(code: String) {
        if (code == selectedCode && history !is LoadState.NotLoaded) return
        selectedCode = code
        selectedStation = LoadState.Loading
        history = LoadState.Loading
        prediction = LoadState.Loading
        backtest = LoadState.NotLoaded
        launchLoad({ api.station(baseUrl, code) }) { result ->
            selectedStation = when (result) {
                is LoadState.Data -> LoadState.Data(result.value.station)
                is LoadState.Error -> result
                LoadState.Offline -> LoadState.Offline
                LoadState.Loading -> LoadState.Loading
                LoadState.NotLoaded -> LoadState.NotLoaded
            }
        }
        launchLoad({ api.history(baseUrl, code) }) { history = it }
        launchLoad({ api.prediction(baseUrl, code) }) { prediction = it }
    }

    fun runBacktest(target: String, from: String = "", to: String = "") {
        if (selectedCode.isBlank()) return
        backtest = LoadState.Loading
        launchLoad({ api.backtest(baseUrl, selectedCode, target, from, to) }) { backtest = it }
    }

    fun loadPerformance(target: String) {
        performance = LoadState.Loading
        launchLoad({ api.performance(baseUrl, target) }) { performance = it }
    }

    fun loadScenarioTemplate() {
        scenarioTemplate = LoadState.Loading
        launchLoad({ api.scenarioTemplate(baseUrl) }) { scenarioTemplate = it }
    }

    fun loadScenarioExample(name: String) {
        scenario = LoadState.Loading
        launchLoad({ api.scenarioExample(baseUrl, name) }) { scenario = it }
    }

    fun validateScenario(uri: Uri) {
        scenarioValidation = LoadState.Loading
        viewModelScope.launch {
            val result: LoadState<ScenarioResponse> = try {
                val app = getApplication<Application>()
                val csv = withContext(Dispatchers.IO) {
                    app.contentResolver.openInputStream(uri)?.bufferedReader()?.use { it.readText() }
                        ?: throw IllegalArgumentException("Could not open the selected CSV file.")
                }
                LoadState.Data(withContext(Dispatchers.IO) { api.validateScenario(baseUrl, csv) })
            } catch (_: java.net.UnknownHostException) {
                LoadState.Offline
            } catch (_: java.net.ConnectException) {
                LoadState.Offline
            } catch (_: java.net.SocketTimeoutException) {
                LoadState.Offline
            } catch (error: Exception) {
                LoadState.Error(error.message ?: "Scenario validation failed")
            }
            scenarioValidation = result
        }
    }

    private fun loadStations() {
        stations = LoadState.Loading
        launchLoad({ api.stations(baseUrl) }) { result ->
            stations = when (result) {
                is LoadState.Data -> LoadState.Data(result.value.stations)
                is LoadState.Error -> result
                LoadState.Offline -> LoadState.Offline
                LoadState.Loading -> LoadState.Loading
                LoadState.NotLoaded -> LoadState.NotLoaded
            }
            val values = (result as? LoadState.Data)?.value?.stations.orEmpty()
            if (values.isNotEmpty() && selectedCode.isBlank()) selectStation(values.first().station_code)
        }
    }

    private fun loadModelInfo() {
        modelInfo = LoadState.Loading
        launchLoad({ api.modelInfo(baseUrl) }) { modelInfo = it }
    }

    private fun loadModelFeatures() {
        modelFeatures = LoadState.Loading
        launchLoad({ api.modelFeatures(baseUrl) }) { modelFeatures = it }
    }

    private fun loadSimulations() {
        simulations = LoadState.Loading
        launchLoad({ api.simulations(baseUrl) }) { simulations = it }
    }

    private fun <T> launchLoad(block: () -> T, assign: (LoadState<T>) -> Unit) {
        viewModelScope.launch {
            assign(LoadState.Loading)
            val state: LoadState<T> = try {
                val result = withContext(Dispatchers.IO) { block() }
                LoadState.Data(result)
            } catch (_: java.net.UnknownHostException) {
                LoadState.Offline
            } catch (_: java.net.ConnectException) {
                LoadState.Offline
            } catch (_: java.net.SocketTimeoutException) {
                LoadState.Offline
            } catch (error: Exception) {
                LoadState.Error(error.message ?: "The request failed")
            }
            assign(state)
        }
    }
}
