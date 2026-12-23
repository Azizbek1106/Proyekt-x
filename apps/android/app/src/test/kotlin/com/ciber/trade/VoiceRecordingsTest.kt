package com.ciber.trade

import com.ciber.trade.core.common.AppLanguage
import com.ciber.trade.core.ui.VoiceCue
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File

/** Recordings come in complete sets, one folder for each language of the app. */
class VoiceRecordingsTest {
    @Test fun `each recorded language has every word and nothing else`() {
        val expected = VoiceCue.entries.map { it.fileName }.toSortedSet()
        val folders = File("src/main/assets/voice").listFiles { file -> file.isDirectory }.orEmpty()
        for (folder in folders) {
            assertEquals(folder.name, AppLanguage.fromTag(folder.name)?.tag)
            assertEquals("Recordings in ${folder.name}", expected, folder.list().orEmpty().toSortedSet())
        }
    }
}
