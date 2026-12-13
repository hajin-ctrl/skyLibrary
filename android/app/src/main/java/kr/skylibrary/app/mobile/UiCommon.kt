package kr.skylibrary.app.mobile

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import org.json.JSONObject
import java.time.Instant

class ScreenAction(private val scope:CoroutineScope,private val vm:MobileViewModel){
    var busy by mutableStateOf(false);private set
    var message by mutableStateOf("");private set
    fun run(block:suspend ()->Unit){if(busy)return;busy=true;message="처리 중…";scope.launch{try{block();message="처리 완료"}catch(e:CancellationException){throw e}catch(e:ApiFailure){message=when(e.code){"POLICY_BLOCKED","FORBIDDEN"->"개발 기능이 비활성화되었거나 권한이 없습니다.";"REVISION_CONFLICT"->"기록이 변경되었습니다. 최신 기록을 다시 조회하세요.";"NOT_PUBLISHED"->"공개된 자료가 없습니다.";else->"요청 실패: ${e.status} ${e.code}"};try{vm.syncIdentity()}catch(c:CancellationException){throw c}catch(_:Exception){}}catch(_:Exception){message="연결 또는 처리 실패. 저장 성공 여부를 확인한 뒤 다시 시도하세요."}finally{busy=false}}}
}
@Composable fun action(vm:MobileViewModel):ScreenAction{val scope=rememberCoroutineScope();return remember(scope,vm){ScreenAction(scope,vm)}}
@Composable fun ActionStatus(a:ScreenAction){if(a.busy)LinearProgressIndicator(Modifier.fillMaxWidth());if(a.message.isNotBlank())Text(a.message,style=MaterialTheme.typography.bodyMedium)}
@Composable fun Btn(label:String,enabled:Boolean=true,click:()->Unit){Button(onClick=click,enabled=enabled,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp)){Text(label)}}
@Composable fun LinkBtn(label:String,enabled:Boolean=true,click:()->Unit){OutlinedButton(onClick=click,enabled=enabled,modifier=Modifier.fillMaxWidth().heightIn(min=48.dp)){Text(label)}}
@Composable fun Field(label:String,value:String,onChange:(String)->Unit,secret:Boolean=false,multi:Boolean=false){OutlinedTextField(value=value,onValueChange=onChange,label={Text(label)},singleLine=!multi,visualTransformation=if(secret)PasswordVisualTransformation()else VisualTransformation.None,modifier=Modifier.fillMaxWidth())}
@Composable fun Panel(content:@Composable ColumnScope.()->Unit){Column(Modifier.fillMaxSize().padding(16.dp).verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(10.dp),content=content)}
@Composable fun Title(text:String){Text(text,style=MaterialTheme.typography.headlineSmall)}
@Composable fun SourceRows(data:JSONObject,key:String="sources") {data.rows(key).forEach{Text("출처: ${it.str("agency")} · ${it.str("title")}\n${it.str("source_url")}",style=MaterialTheme.typography.bodySmall)}}
fun openHttps(context:Context,value:String):Boolean=runCatching{val uri=Uri.parse(value);require(uri.scheme=="https" && !uri.host.isNullOrBlank() && uri.userInfo==null);context.startActivity(Intent(Intent.ACTION_VIEW,uri));true}.getOrDefault(false)
fun geo(context:Context,coord:JSONObject):Boolean=runCatching{val lat=coord.getDouble("latitude");val lon=coord.getDouble("longitude");require(lat in -90.0..90.0 && lon in -180.0..180.0);context.startActivity(Intent(Intent.ACTION_VIEW,Uri.parse("geo:$lat,$lon?q=$lat,$lon")));true}.getOrDefault(false)
fun freshness(meta:JSONObject?,now:Instant=Instant.now(),maxAgeSeconds:Long=10800):String = if(meta==null)"unavailable" else checkedFreshness(meta.str("freshness"),meta.str("fetched_at"),meta.str("expires_at"),now,maxAgeSeconds)
fun statusLabel(status:String)=when(status){"fresh"->"최근 조회";"stale"->"오래된 정보 · 최신 확인 필요";else->"조회 불가"}
