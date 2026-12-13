package kr.skylibrary.app.emergency

import java.security.KeyFactory
import java.security.MessageDigest
import java.security.Signature
import java.security.interfaces.ECPublicKey
import java.security.spec.X509EncodedKeySpec
import java.util.Base64
import java.util.UUID

/** Pure JVM verifier, same ASCII format as backend. Only a build-time pinned key is trusted. */
data class Manifest(val id: String, val no: Long, val schema: Int, val minApp: Int, val hash: String,
                    val keyId: String, val signature: String, val issued: Long, val expires: Long) {
    fun bytes(): ByteArray = (listOf("SKYLIBRARY-OFFLINE-V1",id,no,schema,minApp,hash,keyId,issued,expires).joinToString("\n")+"\n").toByteArray(Charsets.US_ASCII)
}
object BundleCrypto {
    fun hex(bytes: ByteArray) = bytes.joinToString("") { "%02x".format(it.toInt() and 255) }
    fun verifyManifest(m: Manifest, pin: String, keyId: String, app: Int, now: Long, floor: Long) {
        require(pin.isNotEmpty() && keyId.matches(Regex("[A-Za-z0-9_-]{1,64}")) && m.keyId==keyId)
        require(UUID.fromString(m.id).toString()==m.id && m.no>0 && m.no>=floor && m.schema==1 && m.minApp in 1..app)
        require(m.hash.matches(Regex("[0-9a-f]{64}")) && m.issued>0 && m.issued<=now && now<m.expires && m.expires-m.issued in 1..86400)
        val key=KeyFactory.getInstance("EC").generatePublic(X509EncodedKeySpec(Base64.getDecoder().decode(pin))) as ECPublicKey
        // P-256 parameters (order, field size); backend additionally enforces curve name.
        require(key.params.curve.field.fieldSize==256 && key.params.order.toString(16)=="ffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551")
        val v=Signature.getInstance("SHA256withECDSA"); v.initVerify(key); v.update(m.bytes()); require(v.verify(Base64.getDecoder().decode(m.signature)))
    }
    fun verify(m: Manifest, payload: ByteArray, pin: String, keyId: String, app: Int, now: Long, floor: Long) {
        verifyManifest(m,pin,keyId,app,now,floor)
        require(payload.size in 1..512000 && hex(MessageDigest.getInstance("SHA-256").digest(payload))==m.hash)
    }
}

/** Conservative offline clock: detailed guidance stops after reboot or observed rollback. */
fun trustedTime(wall:Long, elapsed:Long, boot:Int, anchorWall:Long, anchorElapsed:Long, anchorBoot:Int):Long? {
    if(boot<0 || anchorBoot!=boot || anchorElapsed<0 || elapsed<anchorElapsed || wall<anchorWall)return null
    val predicted=anchorWall+(elapsed-anchorElapsed)/1000
    if(wall+2<predicted)return null
    return maxOf(wall,predicted)
}
