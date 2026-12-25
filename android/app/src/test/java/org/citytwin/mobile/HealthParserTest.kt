package org.citytwin.mobile

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class HealthParserTest {
    @Test fun parsesAvailableHealthContract() {
        assertEquals(HealthResponse("ok", "connected"), HealthParser.parse("""{"status":"ok","database":"connected"}"""))
    }

    @Test fun rejectsUnknownDatabaseState() {
        assertThrows(IllegalArgumentException::class.java) {
            HealthParser.parse("""{"status":"ok","database":"secret"}""")
        }
    }
}
