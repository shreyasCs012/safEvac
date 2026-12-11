package org.citytwin.mobile

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test

class RemoteBackendIntegrationTest {
    @Test fun parsesLiveRemoteApiResponses() {
        val baseUrl = System.getenv("CITY_TWIN_API_BASE_URL")?.trim()?.takeIf(String::isNotEmpty)
        assumeTrue("Set CITY_TWIN_API_BASE_URL to run the live integration check", baseUrl != null)

        val api = TwinApi()
        val health = api.health(baseUrl!!)
        assertEquals("ok", health.status)
        assertEquals("connected", health.database)

        val directory = api.stations(baseUrl)
        assertEquals(directory.count, directory.stations.size)
        assertTrue("Expected actual station records", directory.stations.isNotEmpty())
        assertTrue(directory.stations.any { it.station_name.contains("Matijuri", ignoreCase = true) })
        val station = directory.stations.first()

        val filtered = directory.stations.filter {
            "${it.station_name} ${it.station_code} ${it.river_name.orEmpty()}".contains("Matijuri", ignoreCase = true)
        }
        assertTrue("Local station search should filter the API directory", filtered.isNotEmpty())

        assertEquals(station.station_code, api.station(baseUrl, station.station_code).station.station_code)
        val history = api.history(baseUrl, station.station_code)
        assertEquals(history.count, history.records.size)
        assertTrue("Expected historical records", history.records.isNotEmpty())
        assertNotNull(history.records.first().date)

        assertNotNull(api.prediction(baseUrl, station.station_code)["available"])
        assertTrue(api.modelInfo(baseUrl).available)
        val runs = api.simulations(baseUrl)
        assertEquals(50, runs.limit)
        assertEquals(0, runs.offset)
    }
}
