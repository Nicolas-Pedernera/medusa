package chat.medusa.messenger.net

import org.junit.Assert.assertEquals
import org.junit.Test

class ApiClientTest {
    @Test
    fun `la url del websocket respeta el esquema`() {
        assertEquals(
            "ws://10.0.2.2:8000/ws?token=abc",
            ApiClient("http://10.0.2.2:8000").wsUrl("abc", false),
        )
        assertEquals(
            "wss://example.com/ws?token=abc&invisible=1",
            ApiClient("https://example.com").wsUrl("abc", true),
        )
    }

    @Test
    fun `normaliza la url del servidor`() {
        assertEquals("http://servidor:8000", ApiClient("servidor:8000/").baseUrl)
        assertEquals("https://servidor", ApiClient("https://servidor/").baseUrl)
    }
}
