package kr.skylibrary.app.mobile

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import kr.skylibrary.app.BuildConfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.ResponseBody
import okhttp3.HttpUrl.Companion.toHttpUrl
import retrofit2.Response
import retrofit2.Retrofit
import retrofit2.http.*
import org.json.JSONObject
import org.json.JSONArray
import java.security.KeyStore
import java.util.UUID
import java.util.concurrent.TimeUnit
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

fun obj(vararg pairs:Pair<String,Any?>)=JSONObject().apply{pairs.forEach{(k,v)->put(k,v?:JSONObject.NULL)}}
fun JSONObject.str(key:String)=if(isNull(key)) "" else optString(key,"")
fun JSONObject.rows(key:String="items"):List<JSONObject> = optJSONArray(key)?.let{a->(0 until a.length()).mapNotNull{a.optJSONObject(it)}}?:emptyList()
fun JSONObject.strings(key:String):List<String> = optJSONArray(key)?.let{a->(0 until a.length()).map{a.optString(it)}}?:emptyList()
fun uuid(value:String)=UUID.fromString(value).toString().also{require(it.equals(value,true))}
fun idem()=UUID.randomUUID().toString()
class ApiFailure(val status:Int,val code:String):Exception("HTTP $status · $code")

/** Keys are device-local, nonexportable. No raw tokens are stored in preferences or logs. */
class TokenVault(context:Context){
    private val prefs=context.getSharedPreferences("sky_session15",Context.MODE_PRIVATE)
    private val alias="skylibrary_session15"
    private fun key():SecretKey {
        val ks=KeyStore.getInstance("AndroidKeyStore").apply{load(null)}
        return (ks.getKey(alias,null) as? SecretKey) ?: KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore").run{
            init(KeyGenParameterSpec.Builder(alias,KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT).setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build());generateKey()
        }
    }
    fun read():JSONObject? { return try{
        val value=prefs.getString("pair",null)?:return null
        val raw=Base64.decode(value,Base64.NO_WRAP);require(raw.size>28)
        val cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.DECRYPT_MODE,key(),GCMParameterSpec(128,raw.copyOfRange(0,12)));cipher.updateAAD(BuildConfig.BASE_URL.toByteArray())
        JSONObject(String(cipher.doFinal(raw.copyOfRange(12,raw.size)),Charsets.UTF_8))
    }catch(_:Exception){clear();null} }
    fun save(pair:JSONObject){
        require(pair.str("access_token").isNotBlank() && pair.str("refresh_token").isNotBlank())
        val cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.ENCRYPT_MODE,key());cipher.updateAAD(BuildConfig.BASE_URL.toByteArray());require(cipher.iv.size==12)
        val encrypted=cipher.iv+cipher.doFinal(pair.toString().toByteArray())
        check(prefs.edit().putString("pair",Base64.encodeToString(encrypted,Base64.NO_WRAP)).commit())
    }
    fun clear(){if(!prefs.edit().remove("pair").commit()){KeyStore.getInstance("AndroidKeyStore").apply{load(null);deleteEntry(alias)}}}
}

interface ContractHttp {
    @Streaming @GET suspend fun get(@Url path:String,@QueryMap query:Map<String,String>,@HeaderMap headers:Map<String,String>):Response<ResponseBody>
    @Streaming @POST suspend fun post(@Url path:String,@HeaderMap headers:Map<String,String>,@Body body:RequestBody):Response<ResponseBody>
    @Streaming @PATCH suspend fun patch(@Url path:String,@HeaderMap headers:Map<String,String>,@Body body:RequestBody):Response<ResponseBody>
    @Streaming @PUT suspend fun put(@Url path:String,@HeaderMap headers:Map<String,String>,@Body body:RequestBody):Response<ResponseBody>
    @Streaming @HTTP(method="DELETE",hasBody=true) suspend fun delete(@Url path:String,@HeaderMap headers:Map<String,String>,@Body body:RequestBody):Response<ResponseBody>
    @Streaming @DELETE suspend fun deleteEmpty(@Url path:String,@HeaderMap headers:Map<String,String>):Response<ResponseBody>
}

/** Allowlisted contract operations, same-origin transport, one refresh at a time. */
class ApiClient private constructor(context:Context){
    companion object {
        @Volatile private var shared:ApiClient?=null
        fun instance(context:Context):ApiClient=shared?:synchronized(this){shared?:ApiClient(context.applicationContext).also{shared=it}}
    }
    private val vault=TokenVault(context)
    private val mutex=Mutex()
    private var pair:JSONObject?=null
    private var loaded=false
    private val allowed=context.assets.open("task15_routes.json").bufferedReader().use{reader->
        val a=JSONArray(reader.readText());(0 until a.length()).map{a.getJSONObject(it)}
    }
    private val base=BuildConfig.BASE_URL.toHttpUrl().also{require(it.isHttps || (BuildConfig.DEBUG && it.toString() in setOf("http://10.0.2.2:8000/api/v1/", "http://127.0.0.1:8001/api/v1/")));require(it.encodedPath=="/api/v1/" && it.username.isEmpty() && it.password.isEmpty())}
    private val transport=Retrofit.Builder().baseUrl(base).client(OkHttpClient.Builder().followRedirects(false).followSslRedirects(false).retryOnConnectionFailure(false).callTimeout(12,TimeUnit.SECONDS).build()).build().create(ContractHttp::class.java)
    private fun checkRoute(method:String,path:String){
        require(allowed.any{r->r.str("method")==method && pathMatches(r.str("path"),path)})
    }
    private suspend fun raw(method:String,path:String,query:Map<String,String>,payload:JSONObject?,headers:Map<String,String>):JSONObject=withContext(Dispatchers.IO){
        checkRoute(method,path)
        val body=(payload?:JSONObject()).toString().toRequestBody("application/json".toMediaType())
        val h=mapOf("Cache-Control" to "no-store","Accept" to "application/json")+headers
        val r=when(method){"GET"->transport.get(path,query,h);"POST"->transport.post(path,h,body);"PATCH"->transport.patch(path,h,body);"PUT"->transport.put(path,h,body);"DELETE"->if(payload==null)transport.deleteEmpty(path,h) else transport.delete(path,h,body);else->error("method")}
        if(r.code()==204){r.body()?.close();return@withContext JSONObject()}
        val text=(if(r.isSuccessful)r.body() else r.errorBody())?.use{b->
            val out=java.io.ByteArrayOutputStream();val buf=ByteArray(8192);val input=b.byteStream();while(true){val n=input.read(buf);if(n<0)break;require(out.size()+n<=2_000_000);out.write(buf,0,n)};out.toString("UTF-8")
        }?:""
        val envelope=runCatching{JSONObject(text)}.getOrNull()
        if(!r.isSuccessful)throw ApiFailure(r.code(),envelope?.optJSONObject("error")?.str("code")?.takeIf{it.matches(Regex("[A-Z_]{1,64}"))}?:"REQUEST_FAILED")
        require(envelope?.optBoolean("success")==true)
        when(val data=envelope!!.opt("data")){is JSONObject->data;is JSONArray->obj("items" to data);else->error("invalid response")}
    }
    private fun load(){if(!loaded){pair=vault.read();loaded=true}}
    private fun replace(next:JSONObject){try{vault.save(next);pair=next}catch(e:Exception){pair=null;vault.clear();throw e}}
    private fun forget(){pair=null;loaded=true;vault.clear()}
    suspend fun setSession(tokens:JSONObject)=mutex.withLock{withContext(Dispatchers.IO){replace(tokens)}}
    suspend fun hasSession()=mutex.withLock{withContext(Dispatchers.IO){load();pair!=null}}
    suspend fun clear()=mutex.withLock{withContext(Dispatchers.IO){forget()}}
    suspend fun request(method:String,path:String,query:Map<String,String> = emptyMap(),payload:JSONObject?=null,auth:Boolean=false,idempotency:String?=null,extra:Map<String,String> = emptyMap(),expectedOwner:String?=null):JSONObject{
        require(extra.keys.all{it in setOf("X-Location-Consent","X-Third-Party-Location-Consent","X-Reauth-Token")})
        val h=extra+(idempotency?.let{mapOf("Idempotency-Key" to it)}?:emptyMap())
        require(expectedOwner==null || auth)
        if(!auth)return raw(method,path,query,payload,h)
        return mutex.withLock{
            withContext(Dispatchers.IO){load()}
            fun token()=pair?.str("access_token")?.takeIf{it.isNotBlank()}?:throw ApiFailure(401,"AUTH_REQUIRED")
            suspend fun authorized():JSONObject {
                val authHeaders=mapOf("Authorization" to "Bearer ${token()}")
                if(expectedOwner!=null){
                    val me=raw("GET","users/me",emptyMap(),null,authHeaders)
                    if(me.str("id")!=expectedOwner || !me.str("email").endsWith("@example.invalid",ignoreCase=true))throw ApiFailure(403,"OWNER_MISMATCH")
                }
                return raw(method,path,query,payload,h+authHeaders)
            }
            try{authorized()}
            catch(e:ApiFailure){
                if(e.status!=401 || e.code!="TOKEN_EXPIRED"){if(e.status==401)withContext(Dispatchers.IO){forget()};throw e}
                val refresh=pair?.str("refresh_token")?:throw e
                // Rotation is never retried after ambiguous network failure; sign in again.
                try{val next=raw("POST","auth/refresh",emptyMap(),obj("refresh_token" to refresh),emptyMap());withContext(Dispatchers.IO){replace(next)}}catch(t:Throwable){withContext(kotlinx.coroutines.NonCancellable+Dispatchers.IO){forget()};throw t}
                authorized()
            }
        }
    }
    suspend fun logout(){mutex.withLock{withContext(Dispatchers.IO){load()};try{
        val p=pair?:return@withLock
        // If the access token is expired, rotate once before revoking the latest refresh token.
        try{raw("POST","auth/logout",emptyMap(),obj("refresh_token" to p.str("refresh_token")),mapOf("Authorization" to "Bearer ${p.str("access_token")}"))}
        catch(e:ApiFailure){if(e.code!="TOKEN_EXPIRED")throw e;val n=raw("POST","auth/refresh",emptyMap(),obj("refresh_token" to p.str("refresh_token")),emptyMap());raw("POST","auth/logout",emptyMap(),obj("refresh_token" to n.str("refresh_token")),mapOf("Authorization" to "Bearer ${n.str("access_token")}"))}
    }finally{withContext(kotlinx.coroutines.NonCancellable+Dispatchers.IO){forget()}}}}
}
