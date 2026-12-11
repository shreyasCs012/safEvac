package org.citytwin.mobile

import com.google.gson.Gson
import com.google.gson.JsonParseException

data class HealthResponse(val status: String, val database: String)
data class StationsResponse(val stations: List<AssamStation> = emptyList(), val count: Int = 0)
data class StationResponse(val station: AssamStation)
data class AssamStation(
    val station_code: String,
    val station_name: String,
    val river_name: String?,
    val latitude: Double?,
    val longitude: Double?,
    val coordinate_verification_status: String,
    val coordinate_source: String?,
    val coordinate_precision: String?,
    val notes: String?,
    val mappable: Boolean
)
data class HistoryResponse(
    val station: AssamStation,
    val records: List<HistoryRecord> = emptyList(),
    val count: Int = 0,
    val time_basis: String = "historical source calendar dates"
)
data class HistoryRecord(
    val date: String,
    val station_code: String,
    val station_name: String,
    val level_mean: Double?,
    val level_max: Double?,
    val warning_level: Double?,
    val danger_level: Double?,
    val split: String?
)
data class ModelInfoResponse(
    val available: Boolean,
    val reason: String?,
    val model_type: String?,
    val training_partition: String?,
    val validation_partition: String?,
    val test_partition: String?,
    val features: List<String> = emptyList(),
    val evaluation_metrics: List<EvaluationMetric> = emptyList(),
    val inference_artifacts_available: Boolean,
    val dataset_checksum: String?,
    val model_version: String?,
    val target_definition: String?,
    val limitations: List<String> = emptyList()
)
data class FeatureInventoryResponse(
    val feature_order: List<String> = emptyList(),
    val features: List<ModelFeature> = emptyList(),
    val model_preprocessing: List<String> = emptyList(),
    val split_policy: String? = null,
    val source_semantics: String? = null,
    val inference_from_uploaded_observations: String? = null,
    val inference_unavailable_reason: String? = null,
    val feature_importance: Any? = null,
    val feature_importance_note: String? = null
)
data class ModelFeature(
    val name: String,
    val description: String,
    val unit: String,
    val availability: String,
    val position: Int
)
data class ScenarioResponse(
    val scenario_only: Boolean = true,
    val label: String? = null,
    val threshold_reference_date: String? = null,
    val threshold_caveat: String? = null,
    val rows: List<ScenarioRecord> = emptyList(),
    val accepted_rows: Int = 0,
    val row_count: Int = 0,
    val model_inference: String? = null,
    val model_inference_reason: String? = null
)
data class ScenarioRecord(
    val row_number: Int,
    val station_code: String? = null,
    val observed_at: String? = null,
    val water_level: Double? = null,
    val water_level_unit: String? = null,
    val status: String? = null,
    val reason: String? = null,
    val errors: List<String> = emptyList(),
    val warnings: List<String> = emptyList(),
    val record_type: String? = null,
    val model_probability: Double? = null
)
data class EvaluationMetric(
    val target: String,
    val model: String?,
    val split: String?,
    val rows: Int?,
    val precision: Double?,
    val recall: Double?,
    val f1: Double?,
    val roc_auc: Double?,
    val average_precision: Double?,
    val brier_score: Double?,
    val decision_threshold: Double?
)
data class BacktestResponse(
    val available: Boolean,
    val prediction_type: String,
    val prediction_issue_timestamp: String?,
    val station_code: String,
    val target: String,
    val target_definition: String,
    val model_id: String,
    val dataset_sha256: String?,
    val evaluation_partition: String,
    val metrics: BacktestMetrics,
    val predictions: List<BacktestPrediction> = emptyList(),
    val limitations: List<String> = emptyList()
)
data class BacktestMetrics(
    val rows: Int,
    val tp: Int,
    val fp: Int,
    val fn: Int,
    val tn: Int,
    val precision: Double,
    val recall: Double,
    val f1: Double
)
data class BacktestPrediction(
    val input_observation_date: String,
    val target_observation_date: String,
    val probability: Double,
    val observed_exceedance: Boolean
)
data class StationPerformanceResponse(
    val target: String,
    val target_definition: String,
    val model_id: String,
    val decision_threshold: Double,
    val dataset_sha256: String?,
    val partition: String,
    val stations: List<StationPerformance> = emptyList(),
    val limitations: List<String> = emptyList()
)
data class StationPerformance(
    val station_code: String,
    val partition: String,
    val rows: Int,
    val precision: Double,
    val recall: Double,
    val f1: Double,
    val false_negatives: Int,
    val true_positives: Int,
    val false_positives: Int,
    val true_negatives: Int
)
data class SimulationsResponse(val items: List<SimulationRun> = emptyList(), val limit: Int, val offset: Int)
data class SimulationRun(
    val simulation_id: String,
    val run_mode: String,
    val data_kind: String,
    val scenario_name: String?,
    val created_at: String,
    val completed_at: String,
    val inputs: SimulationInputs,
    val model: SimulationModel,
    val output_references: List<SimulationOutputReference>
)
data class SimulationInputs(
    val rainfall_mm_hr: Double,
    val rain_duration_minutes: Double,
    val simulation_duration_minutes: Double,
    val cell_size_m: Double
)
data class SimulationModel(val name: String, val version: String)
data class SimulationOutputReference(val kind: String, val path: String)

object HealthParser {
    private val gson = Gson()
    fun parse(json: String): HealthResponse {
        val value = try { gson.fromJson(json, HealthResponse::class.java) }
        catch (error: JsonParseException) { throw IllegalArgumentException("Invalid health response", error) }
            ?: throw IllegalArgumentException("Empty health response")
        require(value.status in setOf("ok", "degraded")) { "Unknown API status" }
        require(value.database in setOf("connected", "not_configured", "unavailable")) { "Unknown database status" }
        return value
    }
}

sealed interface LoadState<out T> {
    data object NotLoaded : LoadState<Nothing>
    data object Loading : LoadState<Nothing>
    data object Offline : LoadState<Nothing>
    data class Error(val message: String) : LoadState<Nothing>
    data class Data<T>(val value: T) : LoadState<T>
}

sealed interface ConnectionState {
    data object NotConfigured : ConnectionState
    data object Loading : ConnectionState
    data class Connected(val health: HealthResponse) : ConnectionState
    data object Offline : ConnectionState
    data class Error(val message: String) : ConnectionState
}

class ApiFailure(val code: Int, override val message: String) : Exception(message)
