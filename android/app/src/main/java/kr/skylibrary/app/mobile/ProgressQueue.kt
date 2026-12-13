package kr.skylibrary.app.mobile

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import androidx.room.*
import androidx.work.*
import java.security.KeyStore
import java.util.UUID
import java.util.concurrent.TimeUnit
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.withContext
import org.json.JSONObject
import kr.skylibrary.app.BuildConfig

// Only synthetic test accounts. Offline position checkpoint, never offline credit/completion.
@Entity(tableName="pending_progress")
data class PendingProgress(@PrimaryKey val id:String,val encrypted:ByteArray,val expires:Long)
@Dao interface ProgressDao {
    @Insert(onConflict=OnConflictStrategy.ABORT) suspend fun insert(row:PendingProgress)
    @Query("SELECT * FROM pending_progress WHERE id=:id") suspend fun byId(id:String):PendingProgress?
    @Query("SELECT * FROM pending_progress ORDER BY expires,id LIMIT 50") suspend fun pending():List<PendingProgress>
    @Query("DELETE FROM pending_progress WHERE id=:id") suspend fun remove(id:String)
    @Query("DELETE FROM pending_progress") suspend fun clear()
    @Query("DELETE FROM pending_progress WHERE expires<=:now") suspend fun expire(now:Long)
    @Query("SELECT count(*) FROM pending_progress") suspend fun count():Int
}
@Database(entities=[PendingProgress::class],version=1,exportSchema=false)
abstract class ProgressDb:RoomDatabase(){abstract fun dao():ProgressDao}
object ProgressQueue {
    private const val alias="sky_progress17"
    private const val unique="sky-progress17"
    private const val lifetime=15*60*1000L
    @Volatile private var database:ProgressDb?=null
    private fun db(context:Context)=database?:synchronized(this){database?:Room.databaseBuilder(context.applicationContext,ProgressDb::class.java,"progress17.db").build().also{database=it}}
    @Synchronized private fun key():SecretKey {
        val ks=KeyStore.getInstance("AndroidKeyStore").apply{load(null)}
        return (ks.getKey(alias,null) as? SecretKey)?:KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore").run{
            init(KeyGenParameterSpec.Builder(alias,KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT).setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build());generateKey()
        }
    }
    private fun aad(id:String,expires:Long)="$id:$expires:${BuildConfig.BASE_URL}".toByteArray()
    private fun encrypt(id:String,expires:Long,raw:ByteArray):ByteArray {val cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.ENCRYPT_MODE,key());cipher.updateAAD(aad(id,expires));require(cipher.iv.size==12);return cipher.iv+cipher.doFinal(raw)}
    private fun decode(row:PendingProgress):JSONObject {val c=Cipher.getInstance("AES/GCM/NoPadding");require(row.encrypted.size in 29..32768);c.init(Cipher.DECRYPT_MODE,key(),GCMParameterSpec(128,row.encrypted.copyOfRange(0,12)));c.updateAAD(aad(row.id,row.expires));return JSONObject(String(c.doFinal(row.encrypted.copyOfRange(12,row.encrypted.size)),Charsets.UTF_8))}
    suspend fun enqueue(context:Context,user:JSONObject,version:String,position:Double,revision:Int):Boolean=withContext(Dispatchers.IO){
        if(!BuildConfig.DEBUG||!user.str("email").endsWith("@example.invalid",ignoreCase=true)||!checkpointValid(version,position,revision))return@withContext false
        val uid=uuid(user.str("id"));val id=UUID.randomUUID().toString();val now=System.currentTimeMillis();val expires=now+lifetime
        val data=obj("owner" to uid,"video_version_id" to version,"position_seconds" to position,"revision" to revision,"created" to now)
        val database=db(context);database.withTransaction{val dao=database.dao();dao.expire(now);if(dao.count()>=50)error("queue limit");dao.insert(PendingProgress(id,encrypt(id,expires,data.toString().toByteArray()),expires))}
        val work=OneTimeWorkRequestBuilder<ProgressWorker>().setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()).setBackoffCriteria(BackoffPolicy.EXPONENTIAL,30,TimeUnit.SECONDS).build()
        WorkManager.getInstance(context).enqueueUniqueWork(unique,ExistingWorkPolicy.APPEND_OR_REPLACE,work);true
    }
    /** Only replay exact previously attempted online requests; no raw dialogue, offline scoring,
     * or creation of new offline sessions. Reuse the original idempotency key. */
    suspend fun enqueueAttempt(context:Context,user:JSONObject,path:String,body:JSONObject,requestKey:String):Boolean=withContext(Dispatchers.IO){
        if(!BuildConfig.DEBUG||!user.str("email").endsWith("@example.invalid",ignoreCase=true)||!attemptValid(path,body))return@withContext false
        val uid=uuid(user.str("id"));val id=uuid(requestKey);val now=System.currentTimeMillis();val expiry=now+lifetime
        val data=obj("owner" to uid,"path" to path,"body" to body,"created" to now)
        val raw=data.toString().toByteArray();if(raw.size>32700)return@withContext false
        val database=db(context);database.withTransaction{val dao=database.dao();dao.expire(now);val existing=dao.byId(id)
            if(existing!=null){val old=decode(existing);require(old.str("owner")==uid&&old.str("path")==path&&old.optJSONObject("body")?.toString()==body.toString())}
            else{if(dao.count()>=50)error("queue limit");dao.insert(PendingProgress(id,encrypt(id,expiry,raw),expiry))}}
        val work=OneTimeWorkRequestBuilder<ProgressWorker>().setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()).setBackoffCriteria(BackoffPolicy.EXPONENTIAL,30,TimeUnit.SECONDS).build()
        WorkManager.getInstance(context).enqueueUniqueWork(unique,ExistingWorkPolicy.APPEND_OR_REPLACE,work);true
    }
    private fun attemptValid(path:String,b:JSONObject):Boolean=runCatching{
        require(b.opt("revision") is Int && b.getInt("revision")>=0)
        fun keys(x:JSONObject)=x.keys().asSequence().toSet()
        when(path){
            "quizzes/submit"->{require(keys(b)==setOf("result_id","revision","answers"));uuid(b.getString("result_id"));val answers=b.getJSONArray("answers");require(answers.length() in 1..100);val ids=mutableSetOf<String>();for(i in 0 until answers.length()){val x=answers.getJSONObject(i);require(keys(x)==setOf("question_id","choice_id"));require(ids.add(uuid(x.getString("question_id"))));uuid(x.getString("choice_id"))}}
            "simulations/answer"->{require(keys(b)==setOf("session_id","step_id","revision","choice_id"));uuid(b.getString("session_id"));uuid(b.getString("step_id"));uuid(b.getString("choice_id"))}
            "simulations/complete"->{require(keys(b)==setOf("session_id","revision"));uuid(b.getString("session_id"))}
            else->error("unsupported queue operation")
        };true
    }.getOrDefault(false)
    suspend fun purge(context:Context)=withContext(Dispatchers.IO){try{WorkManager.getInstance(context).cancelUniqueWork(unique);db(context).dao().clear()}catch(_:Exception){KeyStore.getInstance("AndroidKeyStore").apply{load(null);deleteEntry(alias)}};Unit}
    suspend fun flush(context:Context):Boolean=withContext(Dispatchers.IO){
        val dao=db(context).dao();dao.expire(System.currentTimeMillis());val api=ApiClient.instance(context)
        for(row in dao.pending()){
            val x=try{decode(row)}catch(_:Exception){dao.remove(row.id);continue}
            val now=System.currentTimeMillis();val path=x.str("path");val body=x.optJSONObject("body")
            val valid=if(path.isBlank())checkpointValid(x.str("video_version_id"),x.optDouble("position_seconds"),x.optInt("revision",-1))else body!=null&&attemptValid(path,body)
            if(!BuildConfig.DEBUG||now<x.optLong("created")||row.expires<=now||row.expires-now>lifetime||!valid){dao.remove(row.id);continue}
            try{
                if(path.isNotBlank())api.request("POST",path,payload=body,auth=true,idempotency=row.id,expectedOwner=uuid(x.str("owner")))
                else api.request("POST","education/progress",payload=obj("video_version_id" to x.str("video_version_id"),"position_seconds" to x.optDouble("position_seconds"),"revision" to x.optInt("revision"),"watched_delta_seconds" to 0.0,"event_type" to "seek"),auth=true,idempotency=row.id,expectedOwner=uuid(x.str("owner")))
                dao.remove(row.id)
            }catch(e:CancellationException){throw e}catch(e:ApiFailure){if(e.status in listOf(400,401,403,404,409,422)){dao.remove(row.id)}else return@withContext false}catch(_:Exception){return@withContext false}
        };true
    }
}
class ProgressWorker(context:Context,params:WorkerParameters):CoroutineWorker(context,params){
    override suspend fun doWork():Result=try{if(ProgressQueue.flush(applicationContext))Result.success() else Result.retry()}catch(e:CancellationException){throw e}catch(_:Exception){Result.retry()}
}
