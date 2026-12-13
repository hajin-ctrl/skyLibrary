package kr.skylibrary.app.mobile

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationManager
import android.os.Build
import android.os.CancellationSignal
import android.os.SystemClock
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull
import org.json.JSONObject
import java.time.Instant
import kotlin.coroutines.resume

@Composable fun RegionPicker(vm:MobileViewModel,enabled:Boolean=true){val a=action(vm);val selected by vm.region.collectAsStateWithLifecycle();var q by remember{mutableStateOf("")};var found by remember{mutableStateOf<List<JSONObject>>(emptyList())}
    Text("지역: ${selected?.second?:"선택하지 않음"}");Field("지역명 (정밀 위치 불필요)",q,{q=it;found=emptyList()});LinkBtn("공식 지역 검색",enabled&&!a.busy&&q.isNotBlank()){a.run{found=vm.api.request("GET","regions",mapOf("q" to q.take(64),"limit" to "20")).rows()}};found.forEach{r->LinkBtn(r.str("name"),enabled&&!a.busy){vm.chooseRegion(r.str("code"),r.str("name"));found=emptyList()}};ActionStatus(a)
}
@Composable fun AirData(r:JSONObject?,tick:Instant){
    val measurement=r?.optJSONObject("measurement");val ms=r?.optJSONObject("measurement_status");val alerts=r?.optJSONArray("alerts");val als=r?.optJSONObject("alert_status");val mStatus=freshness(ms,tick,10800);val aStatus=freshness(als,tick,1800)
    Text("측정: ${statusLabel(mStatus)}");Text("갱신: ${ms?.str("fetched_at")?.ifBlank{"미확인"}?:"미확인"}")
    if(mStatus!="unavailable"&&measurement!=null){Text("측정소: ${measurement.str("station_name")} · ${measurement.str("measured_at")}");Text("PM10: ${measurement.str("pm10").ifBlank{"미확인"}} µg/m³ · ${measurement.str("pm10_grade").ifBlank{"등급 미확인"}}");Text("PM2.5: ${measurement.str("pm25").ifBlank{"미확인"}} µg/m³ · ${measurement.str("pm25_grade").ifBlank{"등급 미확인"}}") }else Text("PM10 · PM2.5 조회 불가")
    Text("공식 주의보·경보: ${statusLabel(aStatus)}");Text("갱신: ${als?.str("fetched_at")?.ifBlank{"미확인"}?:"미확인"}")
    if(aStatus=="unavailable"||alerts==null)Text("경보 여부를 확인할 수 없습니다.")else if(alerts.length()==0)Text("${if(aStatus=="stale")"이전 조회에서" else "이번 조회에서"} 수신된 경보가 없습니다. 위험 없음의 보장은 아닙니다.")else r!!.rows("alerts").forEach{a->Text("${a.str("pollutant")} · ${if(a.str("alert_level")=="warning")"경보" else "주의보"} · ${a.str("issued_at")}")}
    listOf(ms,als).forEach{m->m?.optJSONObject("source")?.let{Text("출처: ${it.str("agency")} · ${it.str("source_url")}",style=MaterialTheme.typography.bodySmall)}}
}
@Composable fun AirPopup(vm:MobileViewModel,onDismiss:()->Unit,onEmergency:()->Unit){
    val region by vm.region.collectAsStateWithLifecycle();var data by remember{mutableStateOf<JSONObject?>(null)};var tick by remember{mutableStateOf(Instant.now())};var loading by remember{mutableStateOf(false)}
    LaunchedEffect(region){data=null;region?.let{r->loading=true;try{data=vm.api.request("GET","air-quality",mapOf("region_code" to r.first))}catch(e:CancellationException){throw e}catch(_:Exception){data=null}finally{loading=false}}}
    LaunchedEffect(Unit){while(true){tick=Instant.now();delay(1000)}}
    AlertDialog(onDismissRequest=onDismiss,title={Text("오늘의 공기질")},text={Column{Text(region?.second?:"지역 선택 전 · 조회 불가");if(loading)LinearProgressIndicator();AirData(data,tick);Text("지역은 실시간 정보 메뉴에서 선택할 수 있습니다.")}},confirmButton={TextButton(onClick=onDismiss){Text("닫기")}},dismissButton={TextButton(onClick={onDismiss();onEmergency()}){Text("긴급 도움")}})
}
/** Foreground approximate fix only. No location is retained or sent to a model. */
private suspend fun currentFix(context:Context,precise:Boolean):Location?{
    if(Build.VERSION.SDK_INT<30||context.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)!=PackageManager.PERMISSION_GRANTED)return null
    val manager=context.getSystemService(LocationManager::class.java)?:return null
    val provider=if(precise && context.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)==PackageManager.PERMISSION_GRANTED)LocationManager.GPS_PROVIDER else LocationManager.NETWORK_PROVIDER
    if(!manager.isProviderEnabled(provider))return null
    return withTimeoutOrNull(8000){suspendCancellableCoroutine<Location?>{cont->val signal=CancellationSignal();cont.invokeOnCancellation{signal.cancel()};try{manager.getCurrentLocation(provider,signal,context.mainExecutor){loc->if(cont.isActive)cont.resume(loc?.takeIf{SystemClock.elapsedRealtimeNanos()-it.elapsedRealtimeNanos in 0..60_000_000_000L})}}catch(_:Exception){if(cont.isActive)cont.resume(null)}}}
}
@Composable fun LiveScreen(vm:MobileViewModel){
    val api=vm.api;val a=action(vm);val context=LocalContext.current;val region by vm.region.collectAsStateWithLifecycle();var result by remember{mutableStateOf<JSONObject?>(null)};var kind by remember{mutableStateOf("")};var tick by remember{mutableStateOf(Instant.now())};var gpsType by remember{mutableStateOf("")};var locationDialog by remember{mutableStateOf(false)};var precise by remember{mutableStateOf(false)};var mapCoord by remember{mutableStateOf<JSONObject?>(null)}
    fun fetchLocation(type:String){a.run{result=null;kind=type;mapCoord=null;val loc=currentFix(context,precise)?:throw IllegalStateException("location unavailable");val body=obj("coordinates" to obj("latitude" to loc.latitude,"longitude" to loc.longitude),"radius_m" to 3000,"limit" to 20);if(type!="aed")body.put("disaster_type",type);result=api.request("POST",if(type=="aed")"locations/aed/search" else "locations/shelters/search",payload=body,extra=mapOf("X-Location-Consent" to "granted"))}}
    val permission=rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()){allowed->if(allowed[Manifest.permission.ACCESS_COARSE_LOCATION]==true || context.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)==PackageManager.PERMISSION_GRANTED)fetchLocation(gpsType)else{result=null;kind=gpsType}}
    LaunchedEffect(region){result=null;kind="";mapCoord=null};LaunchedEffect(Unit){while(true){tick=Instant.now();delay(1000)}}
    Panel{Title("실시간 안전 정보");RegionPicker(vm,!a.busy&&!locationDialog)
        val r=region;listOf("air" to "미세먼지·공식 경보","disaster" to "재난문자","infection" to "감염병 공식 자료","aed" to "AED","civil_defense" to "민방위 대피시설","earthquake" to "지진 옥외대피장소").forEach{(k,l)->Btn(l,!a.busy&&(r!=null||k=="infection")){a.run{result=null;mapCoord=null;kind=k;val q=mutableMapOf<String,String>();if(r!=null&&k!="infection")q["region_code"]=r.first;val path=when(k){"air"->"air-quality";"disaster"->"disasters";"infection"->"infections";"aed"->"locations/aed";else->{q["disaster_type"]=k;"locations/shelters"}};result=api.request("GET",path,q)}}}
        Text("현재 위치 주변 시설 (1회 사용)");listOf("aed" to "AED","civil_defense" to "민방위","earthquake" to "지진").forEach{(k,l)->LinkBtn("$l 주변 검색",!a.busy){gpsType=k;precise=false;locationDialog=true}}
        if(locationDialog)AlertDialog(onDismissRequest={locationDialog=false},title={Text("위치 사용 동의")},text={Column{Text("현재 위치를 개발 서버에 1회 전송해 주변 시설을 검색합니다. 위치는 저장하지 않습니다. 기본은 대략적 위치입니다. Android 11 미만 또는 거부 시 수동 검색을 이용하세요.");Row{Checkbox(checked=precise,onCheckedChange={precise=it});Text("정확한 GPS가 꼭 필요한 경우 허용")}}},confirmButton={TextButton(onClick={locationDialog=false;if(context.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)==PackageManager.PERMISSION_GRANTED && (!precise||context.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)==PackageManager.PERMISSION_GRANTED))fetchLocation(gpsType)else permission.launch(if(precise)arrayOf(Manifest.permission.ACCESS_FINE_LOCATION,Manifest.permission.ACCESS_COARSE_LOCATION)else arrayOf(Manifest.permission.ACCESS_COARSE_LOCATION))}){Text("이번에만 사용")}},dismissButton={TextButton(onClick={locationDialog=false}){Text("거부")}})
        if(kind=="air")AirData(result,tick) else if(kind.isNotBlank()){
            val meta=result?.optJSONObject("status");val status=freshness(meta,tick,when(kind){"disaster"->900;"infection"->172800;else->259200}.toLong());Text(statusLabel(status));Text("갱신: ${meta?.str("fetched_at")?.ifBlank{"미확인"}?:"미확인"}");meta?.optJSONObject("source")?.let{Text("${it.str("agency")} · ${it.str("source_url")}")}
            if(status!="unavailable"&&result?.optJSONArray("items")!=null){val items=result!!.rows();if(items.isEmpty())Text("조회된 자료가 없습니다. 위험이 없다는 의미는 아닙니다.");items.forEach{item->Card(Modifier.fillMaxWidth()){Column{Text(item.str("name").ifBlank{item.str("title").ifBlank{item.str("body")}});listOf("address","issued_at","published_at","availability","distance_m","disaster_type").forEach{k->if(item.str(k).isNotBlank())Text("$k: ${item.str(k)}")};item.optJSONObject("coordinates")?.let{coord->Text("거리 정보는 직선거리이며 실제 이동 경로가 아닙니다.");LinkBtn("지도 앱에서 시설 보기"){geo(context,coord)};LinkBtn("앱 내부 지도 · 시설 좌표 전송"){mapCoord=coord};LinkBtn("외부 지도 도보 경로 · 시설 좌표만 전송",status=="fresh"){walkingDirectionsUrl(coord.optDouble("latitude"),coord.optDouble("longitude"))?.let{openHttps(context,it)}}};val url=item.str("source_url").ifBlank{item.optJSONObject("source")?.str("source_url")?:""};if(url.startsWith("https://"))LinkBtn("공식 원문 열기"){openHttps(context,url)}}}}}else Text("정보를 확인할 수 없습니다.")
        }
        val meta=result?.optJSONObject("status")
        if(kind in setOf("aed","civil_defense","earthquake") && freshness(meta,tick,259200)!="unavailable")mapCoord?.let{LinkBtn("지도 닫기"){mapCoord=null};FacilityMap(it)}
        ActionStatus(a)
    }
}
@Composable fun CardsScreen(vm:MobileViewModel){val a=action(vm);var cards by remember{mutableStateOf<List<JSONObject>>(emptyList())};var loaded by remember{mutableStateOf(false)};var detail by remember{mutableStateOf<JSONObject?>(null)}
    Panel{Title("오늘의 안전 카드뉴스");Btn("오늘 자료 조회",!a.busy){a.run{detail=null;loaded=false;cards=vm.api.request("GET","card-news",mapOf("limit" to "3")).rows().take(3);loaded=true}};if(loaded&&cards.size<3)Text("승인된 자료 부족: ${cards.size}/3개 · 허위 자료로 채우지 않습니다.");cards.forEach{r->LinkBtn(r.str("title"),!a.busy){a.run{detail=vm.api.request("GET","card-news/${uuid(r.str("content_id"))}")}}};detail?.let{d->Title(d.str("title"));Text(d.str("body"));SourceRows(d);ReportButtons(vm,d.str("version_id"))};ActionStatus(a)}
}
@Composable fun AiScreen(vm:MobileViewModel,goEmergency:()->Unit,goAccount:()->Unit){val a=action(vm);val api=vm.api;val user by vm.user.collectAsStateWithLifecycle();val grade by vm.grade.collectAsStateWithLifecycle();var input by remember{mutableStateOf("")};var job by remember{mutableStateOf("")};var state by remember{mutableStateOf("")};var result by remember{mutableStateOf<JSONObject?>(null)};var token by remember{mutableStateOf("")};var revision by remember{mutableIntStateOf(0)};var conversation by remember{mutableStateOf("")};var conversations by remember{mutableStateOf<List<JSONObject>>(emptyList())};var history by remember{mutableStateOf<List<JSONObject>>(emptyList())};var sent by remember{mutableStateOf<Pair<JSONObject,String>?>(null)}
    fun accept(r:JSONObject){result=r;revision=r.optInt("revision");token=r.str("context_token");state="완료";job="";sent=null}
    LaunchedEffect(job){val id=job;if(id.isBlank())return@LaunchedEffect;try{repeat(35){delay(1000);val j=api.request("GET","ai/jobs/${uuid(id)}",auth=true);if(job!=id)return@LaunchedEffect;state=j.str("status");if(state=="succeeded"){j.optJSONObject("result")?.let{accept(it)}?:run{job="";state="답변 없음"};return@LaunchedEffect};if(state in setOf("failed","cancelled","expired")){job="";sent=null;return@LaunchedEffect}};state="응답 지연 · 다시 확인 또는 취소"}catch(e:CancellationException){throw e}catch(_:Exception){state="작업 조회 불가 · 취소 또는 다시 확인"}}
    Panel{Title("AI 안전교육 질문");Text("이름·주소·전화번호 등 개인정보를 입력하지 마세요. 실제 긴급 상황은 질문 대신 신고와 도움 요청을 이용하세요.");Btn("긴급 도움",true,goEmergency)
        if(user==null)Btn("테스트 로그인",true,goAccount)else{
            Text("학년: ${GRADES[grade]}");Field("질문",input,{input=it},multi=true)
            Btn(if(sent!=null)"동일 질문 접수 재확인" else "질문 전송",!a.busy&&job.isBlank()&&(input.isNotBlank()||sent!=null)){a.run{if(sent==null){val b=obj("message" to input.take(2000),"grade_code" to grade,"revision" to revision);if(conversation.isNotBlank())b.put("conversation_id",conversation)else if(token.isNotBlank())b.put("context_token",token);sent=b to idem()};val p=sent!!;result=null;val r=api.request("POST","ai/chat",payload=p.first,auth=true,idempotency=p.second);input="";if(r.has("mode"))accept(r)else{job=r.str("id");state=r.str("status")}}}
            if(job.isNotBlank()){LinkBtn("작업 취소",!a.busy){a.run{api.request("DELETE","ai/jobs/${uuid(job)}",auth=true);job="";sent=null;state="취소 요청됨"}};LinkBtn("작업 상태 다시 조회",!a.busy){a.run{val r=api.request("GET","ai/jobs/${uuid(job)}",auth=true);state=r.str("status");if(state=="succeeded")r.optJSONObject("result")?.let{accept(it)}else if(state in setOf("failed","cancelled","expired")){job="";sent=null}}}}
            Text(state);result?.let{r->if(r.str("mode")=="emergency_redirect"){Text("긴급 상황은 별도 도움 화면에서 처리합니다.");Btn("긴급 도움",true,goEmergency)}else{Text(r.str("answer").ifBlank{"검수된 근거를 확인할 수 없어 답변을 보류합니다."});SourceRows(r,"citations")}}
            LinkBtn("새 질문 흐름",!a.busy&&job.isBlank()){result=null;token="";revision=0;conversation="";sent=null;history=emptyList();state=""}
            HorizontalDivider();Text("임시 대화 기록 (서버 정책 동의 필요)");LinkBtn("대화 목록",!a.busy){a.run{conversations=api.request("GET","ai/conversations",auth=true).rows()}}
            listOf("education" to "교육","live" to "실시간").forEach{(m,label)->LinkBtn("$label 대화 생성",!a.busy&&job.isBlank()){a.run{val c=api.request("POST","ai/conversations",payload=obj("mode" to m,"title" to "안전 학습"),auth=true,idempotency=idem());conversation=c.str("id");token="";revision=0;sent=null;history=emptyList();result=null}}}
            conversations.forEach{c->Text(c.str("title"));LinkBtn("기록 조회",!a.busy){a.run{history=api.request("GET","ai/conversations/${uuid(c.str("id"))}",auth=true).rows("messages")}};LinkBtn("기록 삭제",!a.busy&&job.isBlank()){a.run{api.request("DELETE","ai/conversations/${uuid(c.str("id"))}",auth=true);conversations=conversations.filter{it.str("id")!=c.str("id")};if(conversation==c.str("id")){conversation="";revision=0;token=""};history=emptyList()}}};history.forEach{m->Text("${m.str("role")}: ${m.str("body")}");SourceRows(m,"citations")}
        };ActionStatus(a)
    }
}
