package org.citytwin.mobile

import android.Manifest
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.graphics.Color as AndroidColor
import android.webkit.GeolocationPermissions
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.core.content.ContextCompat
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.ViewModelProvider

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { WebDashboard() }
    }
}

@Composable
private fun WebDashboard() {
    var webView by remember { mutableStateOf<WebView?>(null) }
    var canGoBack by remember { mutableStateOf(false) }
    var loadError by remember { mutableStateOf<String?>(null) }
    var reloadKey by remember { mutableIntStateOf(0) }
    var pendingFileCallback by remember { mutableStateOf<ValueCallback<Array<Uri>>?>(null) }
    var pendingGeoCallback by remember { mutableStateOf<Pair<String, GeolocationPermissions.Callback>?>(null) }
    val context = LocalContext.current
    val webUrl = BuildConfig.WEB_FRONTEND_URL

    val filePicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        pendingFileCallback?.onReceiveValue(if (uri != null) arrayOf(uri) else emptyArray())
        pendingFileCallback = null
    }

    val locationPermissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { grants ->
        val granted = grants[Manifest.permission.ACCESS_FINE_LOCATION] == true ||
            grants[Manifest.permission.ACCESS_COARSE_LOCATION] == true
        pendingGeoCallback?.let { (origin, callback) ->
            callback.invoke(origin, granted, false)
        }
        pendingGeoCallback = null
    }

    BackHandler(enabled = canGoBack) {
        webView?.goBack()
    }

    DisposableEffect(Unit) {
        onDispose {
            pendingFileCallback?.onReceiveValue(null)
            pendingFileCallback = null
            webView?.destroy()
            webView = null
        }
    }

    Box(Modifier.fillMaxSize().background(Color(0xFF080E13))) {
        if (webUrl.isNotBlank()) {
            AndroidView(
                modifier = Modifier.fillMaxSize(),
                factory = { viewContext ->
                    WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG)
                    WebView(viewContext).apply {
                        layoutParams = android.view.ViewGroup.LayoutParams(
                            android.view.ViewGroup.LayoutParams.MATCH_PARENT,
                            android.view.ViewGroup.LayoutParams.MATCH_PARENT
                        )
                        setBackgroundColor(AndroidColor.rgb(8, 14, 19))
                        settings.javaScriptEnabled = true
                        settings.domStorageEnabled = true
                        settings.loadsImagesAutomatically = true
                        settings.useWideViewPort = true
                        settings.loadWithOverviewMode = true
                        settings.allowFileAccess = true
                        settings.setGeolocationEnabled(true)
                        if (BuildConfig.DEBUG) {
                            settings.mixedContentMode = android.webkit.WebSettings.MIXED_CONTENT_ALWAYS_ALLOW
                        }
                        webChromeClient = object : WebChromeClient() {
                            override fun onGeolocationPermissionsShowPrompt(
                                origin: String?,
                                callback: GeolocationPermissions.Callback?
                            ) {
                                if (origin == null || callback == null) return
                                val hasFine = ContextCompat.checkSelfPermission(
                                    context, Manifest.permission.ACCESS_FINE_LOCATION
                                ) == PackageManager.PERMISSION_GRANTED
                                val hasCoarse = ContextCompat.checkSelfPermission(
                                    context, Manifest.permission.ACCESS_COARSE_LOCATION
                                ) == PackageManager.PERMISSION_GRANTED
                                if (hasFine || hasCoarse) {
                                    callback.invoke(origin, true, false)
                                } else {
                                    pendingGeoCallback = origin to callback
                                    locationPermissionLauncher.launch(
                                        arrayOf(
                                            Manifest.permission.ACCESS_FINE_LOCATION,
                                            Manifest.permission.ACCESS_COARSE_LOCATION
                                        )
                                    )
                                }
                            }

                            override fun onShowFileChooser(
                                view: WebView?,
                                filePathCallback: ValueCallback<Array<Uri>>?,
                                fileChooserParams: FileChooserParams?
                            ): Boolean {
                                pendingFileCallback?.onReceiveValue(null)
                                pendingFileCallback = filePathCallback
                                return try {
                                    filePicker.launch(arrayOf("text/*", "application/csv", "*/*"))
                                    true
                                } catch (_: Exception) {
                                    pendingFileCallback = null
                                    false
                                }
                            }
                        }
                        webViewClient = object : WebViewClient() {
                            override fun onPageStarted(view: WebView?, url: String?, favicon: android.graphics.Bitmap?) {
                                loadError = null
                                canGoBack = view?.canGoBack() == true
                            }

                            override fun onPageFinished(view: WebView?, url: String?) {
                                canGoBack = view?.canGoBack() == true
                            }

                            override fun onReceivedError(view: WebView?, request: WebResourceRequest?, error: android.webkit.WebResourceError?) {
                                if (request?.isForMainFrame == true) {
                                    loadError = error?.description?.toString() ?: "Could not load the web dashboard."
                                }
                            }
                        }
                        webView = this
                        loadUrl(webUrl)
                    }
                },
                update = { view ->
                    webView = view
                    if (reloadKey > 0 && view.url == null) view.loadUrl(webUrl)
                }
            )
        }

        if (loadError != null || webUrl.isBlank()) {
            Surface(
                modifier = Modifier.align(Alignment.Center).padding(24.dp),
                color = Color(0xFF0E181F),
                shape = RoundedCornerShape(12.dp),
                border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFF32444B))
            ) {
                Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text(if (webUrl.isBlank()) "Web dashboard URL not configured" else "Dashboard unavailable", style = MaterialTheme.typography.titleLarge)
                    Text(
                        if (webUrl.isBlank()) "Set CITY_TWIN_WEB_APP_URL to the HTTPS website origin before building the app."
                        else "Could not reach $webUrl. Check internet connectivity, and for local API access on the emulator run `adb reverse tcp:8010 tcp:8010`.",
                        style = MaterialTheme.typography.bodySmall
                    )
                    loadError?.let { Text(it, color = Color(0xFFE28C82), style = MaterialTheme.typography.bodySmall) }
                    if (webUrl.isNotBlank()) Button(onClick = { loadError = null; webView?.reload() ?: run { reloadKey++ } }) { Text("Retry") }
                }
            }
        }
    }
}

private enum class DashboardTab(val title: String) {
    Overview("Overview"), Map("3D Map"), Stations("River Stations"), Predictions("Predictions"),
    History("Historical Analysis"), Performance("Model Performance"), Features("Model Features"),
    Scenario("Scenario Lab"), Runs("Simulations")
}

private val researchTargets = listOf(
    "target_above_warning_24h", "target_above_danger_24h",
    "target_above_warning_48h", "target_above_danger_48h"
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun CityTwinApp(viewModel: TwinViewModel) {
    var selected by remember { mutableStateOf(DashboardTab.Overview) }
    var url by remember { mutableStateOf(viewModel.baseUrl) }
    var search by remember { mutableStateOf("") }
    var target by remember { mutableStateOf(researchTargets.first()) }
    var dateFrom by remember { mutableStateOf("") }
    var dateTo by remember { mutableStateOf("") }
    var performanceTarget by remember { mutableStateOf(researchTargets.first()) }
    val connection = viewModel.connection
    val stations = (viewModel.stations as? LoadState.Data)?.value.orEmpty()
    val scenarioPicker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) viewModel.validateScenario(uri)
    }

    MaterialTheme(colorScheme = darkColorScheme(
        primary = Color(0xFF61D5C1), onPrimary = Color(0xFF05201D),
        secondary = Color(0xFF91A7AE), background = Color(0xFF080E13),
        surface = Color(0xFF0E181F), surfaceVariant = Color(0xFF142128),
        onSurface = Color(0xFFD9E3E5), onSurfaceVariant = Color(0xFFAAB8BD),
        error = Color(0xFFE28C82), errorContainer = Color(0xFF3B211F),
        onErrorContainer = Color(0xFFFFDAD5)
    )) {
        Scaffold(
            containerColor = Color(0xFF080E13),
            topBar = {
                Column {
                    Row(
                        Modifier.fillMaxWidth().background(Color(0xFF0B141B)).padding(horizontal = 16.dp, vertical = 12.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column(Modifier.weight(1f)) {
                            Text("FIELD / TWIN", color = Color(0xFF7BD8C6), style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
                            Text("RIVER-STAGE RESEARCH SYSTEM", color = Color(0xFF7E8F96), style = MaterialTheme.typography.labelSmall)
                        }
                        Column(horizontalAlignment = Alignment.End) {
                            Text(connectionLabel(connection), color = if (connection is ConnectionState.Connected) Color(0xFF7BD8C6) else Color(0xFFD2A967), style = MaterialTheme.typography.labelSmall)
                            Text("DB  ${databaseLabel(connection).uppercase()}", color = Color(0xFF91A1A7), style = MaterialTheme.typography.labelSmall)
                        }
                    }
                    ScrollableTabRow(
                        selectedTabIndex = DashboardTab.entries.indexOf(selected),
                        edgePadding = 8.dp,
                        containerColor = Color(0xFF0C151C),
                        contentColor = Color(0xFF7BD8C6)
                    ) {
                        DashboardTab.entries.forEach { tab ->
                            Tab(
                                selected = selected == tab,
                                onClick = {
                                    selected = tab
                                    if (tab == DashboardTab.Performance && viewModel.performance is LoadState.NotLoaded) viewModel.loadPerformance(performanceTarget)
                                },
                                selectedContentColor = Color(0xFF7BD8C6),
                                unselectedContentColor = Color(0xFF7E8F96),
                                text = { Text(tab.title, maxLines = 1, style = MaterialTheme.typography.labelSmall) }
                            )
                        }
                    }
                }
            }
        ) { padding ->
            LazyColumn(
                Modifier.padding(padding).fillMaxSize().padding(horizontal = 16.dp, vertical = 12.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                item { Text("ASSAM STATION NETWORK  /  ${selected.title.uppercase()}", style = MaterialTheme.typography.labelSmall, color = Color(0xFF8DA0A8)) }
                item {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Text("Daily river-stage threshold research", style = MaterialTheme.typography.titleMedium)
                        Text("NOT A FORECAST", color = Color(0xFFE2C27F), style = MaterialTheme.typography.labelSmall)
                    }
                }
                if (selected == DashboardTab.Overview) {
                    item {
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                MetricCard("STATION CODES", stations.size.takeIf { it > 0 }?.toString() ?: "—", "Exact identities retained", Modifier.weight(1f))
                                MetricCard("COORDINATE CHECKS", "${stations.count { it.coordinate_verification_status.isNotBlank() }}/${stations.size.takeIf { it > 0 } ?: "—"}", "Source metadata; datum absent", Modifier.weight(1f))
                            }
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                MetricCard("LIVE OBSERVATIONS", "—", "No operational feed", Modifier.weight(1f))
                                MetricCard("LIVE WARNINGS", "—", "Not calculated from archive", Modifier.weight(1f))
                            }
                        }
                    }
                    item { HealthCard(connection, viewModel::refreshAll) }
                    item { OperationalCard(viewModel.prediction) }
                    item { SectionTitle("Backend connection") }
                    item {
                        OutlinedTextField(
                            value = url,
                            onValueChange = { url = it },
                            label = { Text("Backend base URL") },
                            placeholder = { Text("http://127.0.0.1:8010 (emulator)") },
                            singleLine = true,
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                            modifier = Modifier.fillMaxWidth()
                        )
                    }
                    item {
                        Button(onClick = { viewModel.saveBaseUrl(url) }) { Text("Save and check connection") }
                        viewModel.message?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                    }
                    item { Text("Emulator: run `adb reverse tcp:8010 tcp:8010` and use http://127.0.0.1:8010. Physical phones need Tailscale on the same tailnet and a private HTTPS backend origin.") }
                    item { Text("Historical observations and retrospective research are shown in their own tabs and are never operational alerts.") }
                }
                if (selected == DashboardTab.Map) {
                    item { StationMapCard(stations, viewModel.selectedCode) }
                    item { Text("Only the supplied station coordinates are plotted. No verified river lines, administrative boundaries, or flood polygons are available in this app view.", style = MaterialTheme.typography.bodySmall, color = Color(0xFF9AABB0)) }
                    if (viewModel.selectedStation is LoadState.Data) item { StationDetailCard((viewModel.selectedStation as LoadState.Data<AssamStation>).value) }
                }
                if (selected == DashboardTab.Stations) {
                    item {
                        OutlinedTextField(search, { search = it }, label = { Text("Search station or exact code") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                    }
                    when (val state = viewModel.stations) {
                        LoadState.NotLoaded -> item { Text("Set the backend address on Home to load stations.") }
                        LoadState.Loading -> item { ProgressMessage("Loading Assam station directory…") }
                        LoadState.Offline -> item { StateCard("API offline", "Check the backend URL and the emulator tunnel or phone tailnet connection.") }
                        is LoadState.Error -> item { StateCard("Could not load stations", state.message) }
                        is LoadState.Data -> {
                            val filtered = state.value.filter {
                                "${it.station_name} ${it.station_code} ${it.river_name.orEmpty()}".contains(search, ignoreCase = true)
                            }
                            if (state.value.isEmpty()) item { StateCard("Station directory empty", "The backend returned no station records.") }
                            else if (filtered.isEmpty()) item { StateCard("No matching stations", "Try another name or exact station code.") }
                            items(filtered, key = { it.station_code }) { station ->
                                StationRow(station, station.station_code == viewModel.selectedCode) { viewModel.selectStation(station.station_code) }
                            }
                            val selectedStation = state.value.firstOrNull { it.station_code == viewModel.selectedCode }
                            if (selectedStation != null) {
                                when (val detail = viewModel.selectedStation) {
                                    LoadState.NotLoaded -> item { Text("Select a station for its detail record.") }
                                    LoadState.Loading -> item { ProgressMessage("Loading station detail…") }
                                    LoadState.Offline -> item { StateCard("Station detail offline", "Check the backend connection.") }
                                    is LoadState.Error -> item { StateCard("Station detail unavailable", detail.message) }
                                    is LoadState.Data -> item { StationDetailCard(detail.value) }
                                }
                                item { HistoryCard(viewModel.history) }
                            }
                        }
                    }
                }
                if (selected == DashboardTab.Predictions) {
                    item { OperationalCard(viewModel.prediction) }
                    item { Text("The Assam API exposes archived status only. It does not provide a live gauge feed, alert, or operational forecast.", style = MaterialTheme.typography.bodyMedium) }
                }
                if (selected == DashboardTab.History) {
                    item { SectionTitle("Selected station history · ${viewModel.selectedCode.ifBlank { "choose a station" }}") }
                    if (stations.isEmpty()) item { StateCard("Station history unavailable", "Connect the backend and choose a station under River Stations.") }
                    else {
                        item { StationPickerRow(stations, viewModel.selectedCode, viewModel::selectStation) }
                        item { HistoryCard(viewModel.history) }
                    }
                }
                if (selected == DashboardTab.Performance) {
                    item { Text("Saved model information and retrospective test results", style = MaterialTheme.typography.titleLarge) }
                    item { ModelInfoCard(viewModel.modelInfo) }
                    item { TargetSelector(target, { target = it }, researchTargets) }
                    item {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedTextField(dateFrom, { dateFrom = it }, label = { Text("From · YYYY-MM-DD") }, modifier = Modifier.weight(1f))
                            OutlinedTextField(dateTo, { dateTo = it }, label = { Text("To · YYYY-MM-DD") }, modifier = Modifier.weight(1f))
                        }
                    }
                    item {
                        Button(onClick = { viewModel.runBacktest(target, dateFrom, dateTo) }, enabled = viewModel.selectedCode.isNotBlank()) {
                            Text("Run retrospective test for ${viewModel.selectedCode.ifBlank { "selected station" }}")
                        }
                    }
                    item { BacktestCard(viewModel.backtest) }
                    item { Text("Station-wise test performance", style = MaterialTheme.typography.titleMedium) }
                    item { TargetSelector(performanceTarget, { performanceTarget = it; viewModel.loadPerformance(it) }, researchTargets) }
                    item { PerformanceCard(viewModel.performance) }
                    item { Text("Retrospective Assam research only. Calendar-day horizons are not guaranteed exact 24/48-hour forecasts; source publication time is unknown, probabilities are uncalibrated, and results do not transfer to another basin.") }
                }
                if (selected == DashboardTab.Features) {
                    item { ModelFeatureCard(viewModel.modelFeatures) }
                }
                if (selected == DashboardTab.Scenario) {
                    item { ScenarioLabPanel(viewModel, scenarioPicker::launch) }
                }
                if (selected == DashboardTab.Runs) {
                    item { Text("Simulation run metadata", style = MaterialTheme.typography.titleLarge) }
                    item { Text("The API returns run metadata and output references. Raster files are not served to this app.") }
                    when (val state = viewModel.simulations) {
                        LoadState.NotLoaded -> item { Text("Set the backend address on Home to load runs.") }
                        LoadState.Loading -> item { ProgressMessage("Loading /api/simulations…") }
                        LoadState.Offline -> item { StateCard("API offline", "The host could not be reached.") }
                        is LoadState.Error -> item {
                            val title = if (state.message.contains("MongoDB", ignoreCase = true) || state.message.contains("HTTP 503")) "Simulation list unavailable" else "Could not load simulations"
                            StateCard(title, state.message)
                        }
                        is LoadState.Data -> if (state.value.items.isEmpty()) item { StateCard("No simulation runs", "The endpoint returned an empty run list.") } else {
                            items(state.value.items, key = { it.simulation_id }) { run -> SimulationCard(run) }
                        }
                    }
                }
            }
        }
    }
}

private fun connectionLabel(state: ConnectionState): String = when (state) {
    ConnectionState.NotConfigured -> "API NOT CONFIGURED"
    ConnectionState.Loading -> "CHECKING LOCAL API"
    is ConnectionState.Connected -> if (state.health.status == "ok") "LOCAL API READY" else "LOCAL API DEGRADED"
    ConnectionState.Offline -> "LOCAL API OFFLINE"
    is ConnectionState.Error -> "LOCAL API ERROR"
}

@Composable
private fun MetricCard(label: String, value: String, detail: String, modifier: Modifier = Modifier) {
    Card(modifier, colors = CardDefaults.cardColors(containerColor = Color(0xFF0E181F)), shape = RoundedCornerShape(9.dp)) {
        Column(Modifier.fillMaxWidth().padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(label, color = Color(0xFF84959B), style = MaterialTheme.typography.labelSmall)
            Text(value, color = Color(0xFFD9E3E5), style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
            Text(detail, color = Color(0xFF75878E), style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
private fun SectionTitle(text: String) {
    Text(text, color = Color(0xFFD9E3E5), style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Medium)
}

@Composable
private fun StationMapCard(stations: List<AssamStation>, selectedCode: String) {
    val located = stations.filter { it.mappable && it.latitude != null && it.longitude != null }
    OutlinedCard(Modifier.fillMaxWidth(), colors = CardDefaults.outlinedCardColors(containerColor = Color(0xFF0E181F))) {
        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("ASSAM GAUGE LOCATIONS", color = Color(0xFF91A1A7), style = MaterialTheme.typography.labelSmall)
            Text("Station coordinate view", style = MaterialTheme.typography.titleLarge)
            Box(Modifier.fillMaxWidth().height(250.dp).background(Color(0xFF0A141A), RoundedCornerShape(8.dp))) {
                Canvas(Modifier.fillMaxSize().padding(14.dp)) {
                    val grid = Color(0xFF1E3038)
                    for (i in 0..4) {
                        val x = size.width * i / 4f
                        val y = size.height * i / 4f
                        drawLine(grid, Offset(x, 0f), Offset(x, size.height), 1f)
                        drawLine(grid, Offset(0f, y), Offset(size.width, y), 1f)
                    }
                    drawRect(Color(0xFF354A51), style = Stroke(width = 1.5f))
                    val lats = located.mapNotNull { it.latitude }
                    val lons = located.mapNotNull { it.longitude }
                    if (lats.isNotEmpty() && lons.isNotEmpty()) {
                        val minLat = lats.minOrNull()!!; val maxLat = lats.maxOrNull()!!
                        val minLon = lons.minOrNull()!!; val maxLon = lons.maxOrNull()!!
                        located.forEach { station ->
                            val xRatio = if (maxLon == minLon) 0.5f else ((station.longitude!! - minLon) / (maxLon - minLon)).toFloat()
                            val yRatio = if (maxLat == minLat) 0.5f else ((maxLat - station.latitude!!) / (maxLat - minLat)).toFloat()
                            val center = Offset(xRatio * size.width, yRatio * size.height)
                            val selected = station.station_code == selectedCode
                            drawCircle(if (selected) Color(0xFF61D5C1) else Color(0xFF83989F), if (selected) 8f else 4f, center)
                            if (selected) drawCircle(Color(0xFF61D5C1).copy(alpha = .35f), 14f, center)
                        }
                    }
                }
                Text("${located.size} mappable station records", Modifier.align(Alignment.BottomStart).padding(10.dp), color = Color(0xFF91A1A7), style = MaterialTheme.typography.labelSmall)
            }
        }
    }
}

@Composable
private fun StationPickerRow(stations: List<AssamStation>, selectedCode: String, onSelect: (String) -> Unit) {
    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        stations.forEach { station ->
            FilterChip(
                selected = station.station_code == selectedCode,
                onClick = { onSelect(station.station_code) },
                label = { Text(station.station_name, maxLines = 1) }
            )
        }
    }
}

@Composable
private fun HealthCard(state: ConnectionState, refresh: () -> Unit) {
    Card(shape = RoundedCornerShape(16.dp)) {
        Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("API availability", style = MaterialTheme.typography.titleMedium)
            when (state) {
                ConnectionState.NotConfigured -> Text("Not configured. Enter the backend origin below.")
                ConnectionState.Loading -> { CircularProgressIndicator(); Text("Checking GET /api/health…") }
                is ConnectionState.Connected -> Text("API ${state.health.status} · database ${state.health.database}")
                ConnectionState.Offline -> Text("Offline or unreachable. Check the emulator tunnel or phone tailnet and backend URL.")
                is ConnectionState.Error -> Text("Connection error: ${state.message}")
            }
            TextButton(onClick = refresh) { Text("Refresh all data") }
        }
    }
}

@Composable
private fun StationRow(station: AssamStation, selected: Boolean, onClick: () -> Unit) {
    Card(
        modifier = Modifier.fillMaxWidth().clickable(onClick = onClick),
        colors = CardDefaults.cardColors(containerColor = if (selected) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant)
    ) {
        Column(Modifier.padding(14.dp)) {
            Text(station.station_name, style = MaterialTheme.typography.titleMedium)
            Text("${station.station_code} · ${station.river_name ?: "River association unknown"}")
            Text("Coordinates: ${station.coordinate_verification_status}", style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
private fun StationDetailCard(station: AssamStation) {
    Card {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
            Text("${station.station_name} · ${station.station_code}", style = MaterialTheme.typography.titleLarge)
            Text("River: ${station.river_name ?: "not established in source"}")
            Text("Coordinate verification: ${station.coordinate_verification_status}")
            Text("Coordinate source: ${station.coordinate_source ?: "not supplied"} · precision: ${station.coordinate_precision ?: "not supplied"}")
            if (station.mappable && station.latitude != null && station.longitude != null) {
                Text("Source cross-checked coordinates: ${station.latitude}, ${station.longitude}")
                Text("Source CRS/datum is not independently documented; coordinates are not asserted as precise.", style = MaterialTheme.typography.bodySmall)
            } else Text("Coordinates are withheld because this station is not marked mappable by the backend.")
            station.notes?.takeIf { it.isNotBlank() }?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
            Text("Historical observations only. Units and vertical datum are not documented by this project.", style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
private fun OperationalCard(state: LoadState<Map<*, *>>) {
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer)) {
        Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text("Operational prediction unavailable", fontWeight = FontWeight.Bold)
            when (state) {
                LoadState.NotLoaded -> Text("No current gauge feed is configured. Archived data does not produce a live warning.")
                LoadState.Loading -> Text("Checking operational availability…")
                LoadState.Offline -> Text("API offline. No operational prediction is available.")
                is LoadState.Error -> Text("No operational prediction. ${state.message}")
                is LoadState.Data -> Text(state.value["message"]?.toString() ?: "${state.value["reason"] ?: "No live gauge feed is configured."}")
            }
        }
    }
}

@Composable
private fun HistoryCard(state: LoadState<HistoryResponse>) {
    Card {
        Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Historical river-stage record", style = MaterialTheme.typography.titleMedium)
            when (state) {
                LoadState.NotLoaded -> Text("Select a station to load the archive.")
                LoadState.Loading -> ProgressMessage("Loading historical observations…")
                LoadState.Offline -> Text("API offline.")
                is LoadState.Error -> Text(state.message)
                is LoadState.Data -> {
                    val records = state.value.records
                    if (records.isEmpty()) Text("No historical observations were returned for this station.")
                    else {
                        Text("${records.size} archived daily records · ${state.value.time_basis}", style = MaterialTheme.typography.bodySmall)
                        LevelChart(records)
                        val last = records.last()
                        Text("Latest date: ${last.date} · warning ${last.warning_level ?: "—"} · danger ${last.danger_level ?: "—"}", style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
        }
    }
}

@Composable
private fun LevelChart(records: List<HistoryRecord>) {
    val points = remember(records) {
        val stride = maxOf(1, records.size / 180)
        records.filterIndexed { index, _ -> index % stride == 0 || index == records.lastIndex }
    }
    val values = points.flatMap { listOfNotNull(it.level_max, it.level_mean, it.warning_level, it.danger_level) }
    if (values.isEmpty()) { Text("No numeric stage observations to chart."); return }
    val min = (values.minOrNull() ?: 0.0).toFloat()
    val max = (values.maxOrNull() ?: 1.0).toFloat().let { if (it == min) it + 1f else it }
    val maxLine = points.mapNotNull { it.level_max }.map { it.toFloat() }
    val meanLine = points.mapNotNull { it.level_mean }.map { it.toFloat() }
    val warning = points.firstNotNullOfOrNull { it.warning_level }?.toFloat()
    val danger = points.firstNotNullOfOrNull { it.danger_level }?.toFloat()
    Canvas(Modifier.fillMaxWidth().height(190.dp)) {
        val left = 8f; val right = size.width - 8f; val top = 8f; val bottom = size.height - 8f
        fun y(value: Float) = bottom - (value - min) / (max - min) * (bottom - top)
        fun drawSeries(series: List<Float>, color: Color, stroke: Float) {
            if (series.size < 2) return
            val step = (right - left) / (series.size - 1)
            for (index in 0 until series.lastIndex) {
                drawLine(color, Offset(left + index * step, y(series[index])), Offset(left + (index + 1) * step, y(series[index + 1])), strokeWidth = stroke)
            }
        }
        warning?.let { drawLine(Color(0xFFE6B95E), Offset(left, y(it)), Offset(right, y(it)), strokeWidth = 1.5f) }
        danger?.let { drawLine(Color(0xFFD87568), Offset(left, y(it)), Offset(right, y(it)), strokeWidth = 1.5f) }
        drawSeries(meanLine, Color(0xFF7595CB), 2f)
        drawSeries(maxLine, Color(0xFF27A78D), 3f)
    }
    Text("Daily max (green) · daily mean (blue) · warning (amber) · danger (red)", style = MaterialTheme.typography.bodySmall)
    Text("${points.first().date} — ${points.last().date}", style = MaterialTheme.typography.bodySmall)
}

@Composable
private fun ModelInfoCard(state: LoadState<ModelInfoResponse>) {
    Card {
        Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Model and retrospective evaluation", style = MaterialTheme.typography.titleLarge)
            when (state) {
                LoadState.NotLoaded -> Text("Set the backend HTTPS address to load model information.")
                LoadState.Loading -> ProgressMessage("Loading model information…")
                LoadState.Offline -> Text("API offline.")
                is LoadState.Error -> Text(state.message)
                is LoadState.Data -> {
                    val model = state.value
                    Text(model.model_type ?: model.reason ?: "Model metadata unavailable")
                    Text("Version: ${model.model_version ?: "not supplied"} · inference artifacts: ${if (model.inference_artifacts_available) "available" else "unavailable"}")
                    Text("Train: ${model.training_partition ?: "—"} · validation: ${model.validation_partition ?: "—"} · test: ${model.test_partition ?: "—"}", style = MaterialTheme.typography.bodySmall)
                    Text(model.target_definition ?: "Retrospective target definition not supplied.", style = MaterialTheme.typography.bodySmall)
                    Text("Feature columns: ${model.features.joinToString()}", style = MaterialTheme.typography.bodySmall)
                    if (model.evaluation_metrics.isNotEmpty()) {
                        Text("Saved test evaluation · retrospective only", fontWeight = FontWeight.SemiBold)
                        model.evaluation_metrics.forEach { metric ->
                            Text("${targetLabel(metric.target)} · rows ${metric.rows ?: "—"} · P ${metric.precision.fmt()} · R ${metric.recall.fmt()} · F1 ${metric.f1.fmt()} · AUC ${metric.roc_auc.fmt()}")
                        }
                    }
                    model.limitations.forEach { Text("• $it", style = MaterialTheme.typography.bodySmall) }
                }
            }
        }
    }
}

@Composable
private fun ModelFeatureCard(state: LoadState<FeatureInventoryResponse>) {
    OutlinedCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Model feature inventory", style = MaterialTheme.typography.titleLarge)
            when (state) {
                LoadState.NotLoaded -> Text("Connect to the API to load the documented feature vector.")
                LoadState.Loading -> ProgressMessage("Loading model feature inventory…")
                LoadState.Offline -> StateCard("Feature inventory offline", "Check the backend connection and refresh.")
                is LoadState.Error -> StateCard("Feature inventory unavailable", state.message)
                is LoadState.Data -> {
                    val inventory = state.value
                    Text("Feature order: ${inventory.feature_order.joinToString()}", style = MaterialTheme.typography.bodySmall)
                    inventory.features.forEach { feature ->
                        Text("${feature.position}. ${feature.name}", style = MaterialTheme.typography.titleSmall)
                        Text(feature.description, style = MaterialTheme.typography.bodySmall)
                        Text("Unit: ${feature.unit} · Availability: ${feature.availability}", style = MaterialTheme.typography.bodySmall)
                    }
                    inventory.inference_unavailable_reason?.let { Text("Inference unavailable: $it", style = MaterialTheme.typography.bodySmall) }
                    inventory.feature_importance_note?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
                }
            }
        }
    }
}

@Composable
private fun ScenarioLabPanel(viewModel: TwinViewModel, chooseCsv: (String) -> Unit) {
    OutlinedCard(Modifier.fillMaxWidth(), colors = CardDefaults.outlinedCardColors(containerColor = Color(0xFF0E181F))) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("CSV INPUT · SCENARIO ONLY", color = Color(0xFF91A1A7), style = MaterialTheme.typography.labelSmall)
            Text("Validate a station scenario", style = MaterialTheme.typography.titleLarge)
            Text(
                "Uploaded rows are reviewed with the backend validator. They remain unknown where threshold units or feature construction cannot be verified; they never produce alerts or model inference.",
                style = MaterialTheme.typography.bodySmall
            )
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = viewModel::loadScenarioTemplate) { Text("Load CSV template") }
                OutlinedButton(onClick = { chooseCsv("text/*") }) { Text("Choose CSV") }
            }
            when (val template = viewModel.scenarioTemplate) {
                LoadState.NotLoaded -> Unit
                LoadState.Loading -> ProgressMessage("Loading template…")
                LoadState.Offline -> StateCard("Template unavailable", "Check the backend connection.")
                is LoadState.Error -> StateCard("Template unavailable", template.message)
                is LoadState.Data -> Text("CSV columns: ${template.value.trim().lineSequence().firstOrNull().orEmpty()}", style = MaterialTheme.typography.bodySmall)
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(onClick = { viewModel.loadScenarioExample("normal") }, contentPadding = PaddingValues(horizontal = 10.dp, vertical = 12.dp)) { Text("Load normal demo", maxLines = 1) }
                Button(onClick = { viewModel.loadScenarioExample("emergency") }, contentPadding = PaddingValues(horizontal = 10.dp, vertical = 12.dp)) { Text("Load emergency demo", maxLines = 1) }
            }
            when (val scenario = viewModel.scenario) {
                LoadState.NotLoaded -> Text("Synthetic examples come from the API and are clearly labeled; they are not observations.", style = MaterialTheme.typography.bodySmall)
                LoadState.Loading -> ProgressMessage("Loading synthetic example…")
                LoadState.Offline -> StateCard("Scenario example unavailable", "Check the backend connection.")
                is LoadState.Error -> StateCard("Scenario example unavailable", scenario.message)
                is LoadState.Data -> ScenarioResult(scenario.value)
            }
            when (val validation = viewModel.scenarioValidation) {
                LoadState.NotLoaded -> Unit
                LoadState.Loading -> ProgressMessage("Validating uploaded CSV…")
                LoadState.Offline -> StateCard("Validation unavailable", "Check the backend connection.")
                is LoadState.Error -> StateCard("CSV validation failed", validation.message)
                is LoadState.Data -> ScenarioResult(validation.value)
            }
            Text(
                "No unit conversion, stale-as-normal assignment, flood-footprint inference, or saved-model inference is performed.",
                color = Color(0xFFE2C27F), style = MaterialTheme.typography.bodySmall
            )
        }
    }
}

@Composable
private fun ScenarioResult(result: ScenarioResponse) {
    Column(
        Modifier.fillMaxWidth().background(Color(0xFF142128), RoundedCornerShape(8.dp)).padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        Text(result.label ?: "${result.accepted_rows}/${result.row_count} rows accepted", style = MaterialTheme.typography.titleSmall)
        result.threshold_reference_date?.let { Text("Archived threshold date: $it", style = MaterialTheme.typography.bodySmall) }
        result.rows.forEach { row ->
            Text("${row.station_code ?: "Station unknown"} · ${row.status?.uppercase() ?: "UNKNOWN"} · level ${row.water_level?.toString() ?: "—"} ${row.water_level_unit.orEmpty()}", style = MaterialTheme.typography.bodySmall)
            row.reason?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
            row.errors.forEach { Text("Error: $it", color = Color(0xFFFFB4AB), style = MaterialTheme.typography.bodySmall) }
            row.warnings.forEach { Text("Note: $it", color = Color(0xFFE2C27F), style = MaterialTheme.typography.bodySmall) }
        }
        result.threshold_caveat?.let { Text(it, color = Color(0xFFE2C27F), style = MaterialTheme.typography.bodySmall) }
        result.model_inference_reason?.let { Text("Model inference unavailable: $it", style = MaterialTheme.typography.bodySmall) }
    }
}

@Composable
@OptIn(ExperimentalMaterial3Api::class)
private fun TargetSelector(value: String, onValue: (String) -> Unit, targets: List<String>) {
    var expanded by remember { mutableStateOf(false) }
    ExposedDropdownMenuBox(expanded = expanded, onExpandedChange = { expanded = it }) {
        OutlinedTextField(
            value = targetLabel(value), onValueChange = {}, readOnly = true, label = { Text("Research target") },
            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded) },
            modifier = Modifier.menuAnchor().fillMaxWidth()
        )
        ExposedDropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
            targets.forEach { target -> DropdownMenuItem(text = { Text(targetLabel(target)) }, onClick = { onValue(target); expanded = false }) }
        }
    }
}

@Composable
private fun BacktestCard(state: LoadState<BacktestResponse>) {
    Card {
        Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(7.dp)) {
            Text("Retrospective test-set backtest", style = MaterialTheme.typography.titleMedium)
            when (state) {
                LoadState.NotLoaded -> Text("Choose a station and target, then run the test-period request.")
                LoadState.Loading -> ProgressMessage("Scoring archived test records…")
                LoadState.Offline -> Text("API offline.")
                is LoadState.Error -> Text(state.message)
                is LoadState.Data -> {
                    val result = state.value
                    Text("${result.station_code} · ${targetLabel(result.target)} · ${result.evaluation_partition} partition · ${result.metrics.rows} rows")
                    Text("Precision ${result.metrics.precision.fmt()} · Recall ${result.metrics.recall.fmt()} · F1 ${result.metrics.f1.fmt()}")
                    Text("TP ${result.metrics.tp} · FP ${result.metrics.fp} · FN ${result.metrics.fn} · TN ${result.metrics.tn}", style = MaterialTheme.typography.bodySmall)
                    Text(result.target_definition, style = MaterialTheme.typography.bodySmall)
                    BacktestChart(result.predictions)
                    result.limitations.forEach { Text("• $it", style = MaterialTheme.typography.bodySmall) }
                }
            }
        }
    }
}

@Composable
private fun BacktestChart(rows: List<BacktestPrediction>) {
    if (rows.isEmpty()) { Text("No matching test rows."); return }
    val sampled = remember(rows) { val stride = maxOf(1, rows.size / 180); rows.filterIndexed { i, _ -> i % stride == 0 || i == rows.lastIndex } }
    Canvas(Modifier.fillMaxWidth().height(160.dp)) {
        val left = 6f; val right = size.width - 6f; val top = 8f; val bottom = size.height - 8f
        val step = if (sampled.size > 1) (right - left) / (sampled.size - 1) else 0f
        for (index in 0 until sampled.lastIndex) {
            val a = sampled[index]; val b = sampled[index + 1]
            drawLine(Color(0xFF27A78D), Offset(left + index * step, bottom - a.probability.toFloat() * (bottom - top)), Offset(left + (index + 1) * step, bottom - b.probability.toFloat() * (bottom - top)), 2.5f)
            drawLine(Color(0xFFE6B95E), Offset(left + index * step, if (a.observed_exceedance) top else bottom), Offset(left + (index + 1) * step, if (b.observed_exceedance) top else bottom), 1f)
        }
    }
    Text("Model score (green, uncalibrated) · observed future exceedance (amber)", style = MaterialTheme.typography.bodySmall)
    Text("${sampled.first().input_observation_date} — ${sampled.last().input_observation_date}", style = MaterialTheme.typography.bodySmall)
}

@Composable
private fun PerformanceCard(state: LoadState<StationPerformanceResponse>) {
    when (state) {
        LoadState.NotLoaded -> Text("Choose a target to load station-level test performance.")
        LoadState.Loading -> ProgressMessage("Loading test performance…")
        LoadState.Offline -> Text("API offline.")
        is LoadState.Error -> StateCard("Performance unavailable", state.message)
        is LoadState.Data -> Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text("${state.value.partition} partition · ${state.value.stations.size} stations · ${targetLabel(state.value.target)}")
            state.value.stations.forEach { row ->
                Text("${row.station_code} · ${row.rows} rows · P ${row.precision.fmt()} · R ${row.recall.fmt()} · F1 ${row.f1.fmt()} · missed ${row.false_negatives}")
            }
        }
    }
}

@Composable
private fun SimulationCard(run: SimulationRun) {
    Card {
        Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
            Text(run.simulation_id, style = MaterialTheme.typography.titleMedium)
            Text("${run.run_mode} · ${run.data_kind} · ${run.scenario_name ?: "unnamed scenario"}")
            Text("Created ${run.created_at} · completed ${run.completed_at}", style = MaterialTheme.typography.bodySmall)
            Text("${run.model.name} ${run.model.version}")
            Text("Rain ${run.inputs.rainfall_mm_hr} mm/h × ${run.inputs.rain_duration_minutes} min · simulation ${run.inputs.simulation_duration_minutes} min · cell ${run.inputs.cell_size_m} m")
            Text("Output references", fontWeight = FontWeight.SemiBold)
            run.output_references.forEach { Text("${it.kind}: ${it.path}", style = MaterialTheme.typography.bodySmall) }
            Text("References are metadata only; the API does not serve raster bytes.", style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
private fun ProgressMessage(text: String) { Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) { CircularProgressIndicator(Modifier.size(22.dp), strokeWidth = 2.dp); Text(text) } }

@Composable
private fun StateCard(title: String, detail: String) {
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer)) {
        Column(Modifier.fillMaxWidth().padding(14.dp)) { Text(title, fontWeight = FontWeight.Bold); Text(detail) }
    }
}

private fun databaseLabel(state: ConnectionState): String = when (state) {
    is ConnectionState.Connected -> state.health.database
    ConnectionState.NotConfigured -> "not checked"
    ConnectionState.Loading -> "checking"
    ConnectionState.Offline -> "unreachable"
    is ConnectionState.Error -> "unknown"
}

private fun Double?.fmt(): String = this?.let { "%.3f".format(it) } ?: "—"
private fun targetLabel(target: String): String = "${if (target.contains("warning")) "Warning" else "Danger"} · D+${if (target.endsWith("24h")) "1" else "2"}"
