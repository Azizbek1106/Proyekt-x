package com.ciber.trade.core.network

import kotlinx.serialization.KSerializer
import kotlinx.serialization.SerializationException
import kotlinx.serialization.descriptors.PrimitiveKind
import kotlinx.serialization.descriptors.PrimitiveSerialDescriptor
import kotlinx.serialization.descriptors.SerialDescriptor
import kotlinx.serialization.encoding.Decoder
import kotlinx.serialization.encoding.Encoder
import kotlinx.serialization.json.JsonDecoder
import kotlinx.serialization.json.JsonPrimitive
import java.math.BigDecimal

/**
 * Reads a decimal exactly as it was written, from text ("1.0842") or from a JSON number (1.0842). The digits never pass
 * through Double. Written back as text, the form the server expects.
 */
object DecimalSerializer : KSerializer<BigDecimal> {
    override val descriptor: SerialDescriptor = PrimitiveSerialDescriptor("com.ciber.trade.Decimal", PrimitiveKind.STRING)

    override fun deserialize(decoder: Decoder): BigDecimal {
        val text =
            if (decoder is JsonDecoder) {
                (decoder.decodeJsonElement() as? JsonPrimitive)?.content ?: throw SerializationException("A decimal must be text or a number")
            } else {
                decoder.decodeString()
            }
        return try {
            BigDecimal(text)
        } catch (e: NumberFormatException) {
            throw SerializationException("Not a decimal: ${text.take(MAX_SHOWN)}", e)
        }
    }

    override fun serialize(
        encoder: Encoder,
        value: BigDecimal,
    ) = encoder.encodeString(value.toPlainString())

    private const val MAX_SHOWN = 32
}
