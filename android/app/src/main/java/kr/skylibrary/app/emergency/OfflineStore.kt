package kr.skylibrary.app.emergency

import android.content.Context
import android.os.SystemClock
import android.provider.Settings
import androidx.room.*
import androidx.work.*
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.withContext
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import org.json.JSONObject
import java.time.Instant
import java.util.Base64
import java.util.concurrent.TimeUnit
import kr.skylibrary.app.BuildConfig

@Entity(tableName="emergency_bundle")
data class BundleRow(@PrimaryKey val id:Int=1,val high:Long=0,val blocked:Long=0,val hash:String="",val lastWall:Long=0,val anchorElapsed:Long=-1,val anchorBoot:Int=-1,val manifest:String?=null,val payload:ByteArray?=null)
@Dao interface BundleDao {
    @Query("SELECT * FROM emergency_bundle WHERE id=1") suspend fun read():BundleRow?
    @Query("SELECT * FROM emergency_bundle WHERE id=1") fun observe():Flow<BundleRow?>
    @Insert(onConflict=OnConflictStrategy.REPLACE) suspend fun write(row:BundleRow)
}
@Database(entities=[BundleRow::class],version=1,exportSchema=false)
abstract class EmergencyDb:RoomDatabase(){abstract fun bundle():BundleDao
    companion object { @Volatile private var instance:EmergencyDb?=null
        fun get(c:Context)=instance?:synchronized(this){instance?:Room.databaseBuilder(c.applicationContext,EmergencyDb::class.java,"emergency-local.db").build().also{instance=it}}
    }
}
fun manifest(o:JSONObject):Manifest {
    fun sec(k:String):Long {val t=Instant.parse(o.getString(k));require(t.nano==0);return t.epochSecond}
    return Manifest(o.getString("bundle_id"),o.getLong("bundle_no"),o.getInt("schema_version"),o.getInt("min_app_version"),o.getString("content_hash"),o.getString("signing_key_id"),o.getString("signature"),sec("issued_at"),sec("expires_at"))
}
fun wall()=System.currentTimeMillis()/1000
fun boot(c:Context)=runCatching{Settings.Global.getInt(c.contentResolver,Settings.Global.BOOT_COUNT,-1)}.getOrDefault(-1)
fun effectiveTime(c:Context,row:BundleRow?):Long?=row?.let{trustedTime(wall(),SystemClock.elapsedRealtime(),boot(c),it.lastWall,it.anchorElapsed,it.anchorBoot)}
fun verified(row:BundleRow?, now:Long):Pair<Manifest,List<Protocol>>?=try{
    require(row!=null && row.manifest!=null && row.payload!=null && now>=row.lastWall)
    val m=manifest(JSONObject(row.manifest));require(m.no==row.high && m.no>row.blocked && m.hash==row.hash)
    BundleCrypto.verify(m,row.payload,BuildConfig.EMERGENCY_PIN,BuildConfig.EMERGENCY_KEY_ID,BuildConfig.VERSION_CODE,now,row.high)
    m to parseProtocols(row.payload)
}catch(_:Exception){null}
object GuestHttp {
    private val client=OkHttpClient.Builder().followRedirects(false).followSslRedirects(false).callTimeout(5,TimeUnit.SECONDS).build()
    suspend fun data(path:String,params:Map<String,String> = emptyMap()):JSONObject=withContext(Dispatchers.IO){
        require(path in setOf("emergency/offline-version","emergency/offline-bundle","regions","locations/aed","locations/shelters","disasters"))
        val base=BuildConfig.BASE_URL.toHttpUrlOrNull()?:error("no endpoint")
        require(base.isHttps || (BuildConfig.DEBUG && base.toString() in setOf("http://10.0.2.2:8000/api/v1/", "http://127.0.0.1:8001/api/v1/")))
        val url=base.newBuilder().addPathSegments(path).apply{params.forEach{(k,v)->addQueryParameter(k,v)}}.build()
        client.newCall(Request.Builder().url(url).header("Cache-Control","no-store").get().build()).execute().use{r->
            if(r.code==403 || r.code==404)error("not published")
            if(!r.isSuccessful)throw java.io.IOException("unavailable")
            val b=r.body?:error("no body");val input=b.byteStream();val out=java.io.ByteArrayOutputStream();val buf=ByteArray(8192)
            while(true){val n=input.read(buf);if(n<0)break;require(out.size()+n<=800000);out.write(buf,0,n)}
            val obj=JSONObject(out.toString("UTF-8"));require(obj.getBoolean("success"));obj.getJSONObject("data")
        }
    }
}
class EmergencyRefresh(c:Context,p:WorkerParameters):CoroutineWorker(c,p){
    override suspend fun doWork():Result=lock.withLock {
        val db=EmergencyDb.get(applicationContext);val dao=db.bundle();val old=dao.read()?:BundleRow();val at=wall();val elapsed=SystemClock.elapsedRealtime();val bootNo=boot(applicationContext)
        // On observed backward clock movement disable current bundle. Never move high-water down.
        if(at<old.lastWall || (old.anchorBoot==bootNo && old.anchorElapsed>=0 && trustedTime(at,elapsed,bootNo,old.lastWall,old.anchorElapsed,old.anchorBoot)==null)){dao.write(old.copy(blocked=maxOf(old.high,old.blocked),manifest=null,payload=null));return@withLock Result.failure()}
        try{
            val v=GuestHttp.data("emergency/offline-version");val rev=v.getJSONArray("revoked_bundle_nos");var blocked=old.blocked
            for(i in 0 until rev.length())blocked=maxOf(blocked,rev.getLong(i))
            if(blocked>old.blocked)dao.write(old.copy(blocked=blocked,manifest=if(old.high<=blocked)null else old.manifest,payload=if(old.high<=blocked)null else old.payload))
            if(v.isNull("manifest")){dao.write(old.copy(blocked=maxOf(blocked,old.high),lastWall=at,manifest=null,payload=null));return@withLock Result.success()}
            val vm=v.getJSONObject("manifest");val m=manifest(vm)
            BundleCrypto.verifyManifest(m,BuildConfig.EMERGENCY_PIN,BuildConfig.EMERGENCY_KEY_ID,BuildConfig.VERSION_CODE,at,old.high)
            require(m.no>blocked && (m.no!=old.high || old.hash.isEmpty() || m.hash==old.hash))
            // Persist higher signed generation before download; do not keep superseded content.
            val next=old.copy(high=m.no,blocked=blocked,hash=m.hash,lastWall=at,anchorElapsed=elapsed,anchorBoot=bootNo,manifest=null,payload=null)
            if(m.no!=old.high || old.high<=blocked)dao.write(next)
            val bundle=GuestHttp.data("emergency/offline-bundle");val bm=manifest(bundle.getJSONObject("manifest"));require(bm==m)
            val raw=Base64.getDecoder().decode(bundle.getString("payload_base64"));BundleCrypto.verify(m,raw,BuildConfig.EMERGENCY_PIN,BuildConfig.EMERGENCY_KEY_ID,BuildConfig.VERSION_CODE,wall(),m.no);parseProtocols(raw)
            // Recheck current server view after fetching; revocation between requests invalidates.
            val after=GuestHttp.data("emergency/offline-version");if(after.isNull("manifest")){dao.write(next.copy(blocked=maxOf(blocked,m.no)));error("no longer available")};require(manifest(after.getJSONObject("manifest"))==m)
            val rs=after.getJSONArray("revoked_bundle_nos");for(i in 0 until rs.length())blocked=maxOf(blocked,rs.getLong(i));if(blocked>=m.no){dao.write(next.copy(blocked=blocked));error("revoked")}
            val finalAt=wall();val finalElapsed=SystemClock.elapsedRealtime();require(trustedTime(finalAt,finalElapsed,boot(applicationContext),at,elapsed,bootNo)!=null && finalAt<m.expires)
            dao.write(next.copy(blocked=blocked,lastWall=finalAt,anchorElapsed=finalElapsed,anchorBoot=bootNo,manifest=vm.toString(),payload=raw));Result.success()
        }catch(e:CancellationException){throw e}catch(e:java.io.IOException){Result.retry()}catch(_:Exception){val r=dao.read()?:old;dao.write(r.copy(manifest=null,payload=null,lastWall=maxOf(r.lastWall,at)));Result.failure()}
    }
    companion object {
        private val lock=Mutex()
        fun schedule(c:Context){val wm=WorkManager.getInstance(c);val network=Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
            wm.enqueueUniquePeriodicWork("emergency-periodic",ExistingPeriodicWorkPolicy.KEEP,PeriodicWorkRequestBuilder<EmergencyRefresh>(15,TimeUnit.MINUTES).setConstraints(network).build())
            wm.enqueueUniqueWork("emergency-on-open",ExistingWorkPolicy.KEEP,OneTimeWorkRequestBuilder<EmergencyRefresh>().setConstraints(network).build())}
    }
}
