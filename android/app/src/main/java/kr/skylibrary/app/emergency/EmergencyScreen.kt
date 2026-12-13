package kr.skylibrary.app.emergency

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

/** The fixed help UI is always displayed first, independent of storage, auth or network. */
fun dial(c:Context, number:String):Boolean {
    require(number=="119" || number=="112")
    return try{c.startActivity(Intent(Intent.ACTION_DIAL,Uri.parse("tel:$number")));true}catch(_:Exception){false}
}
private fun map(c:Context,lat:Double,lon:Double):Boolean {
    if(!lat.isFinite() || !lon.isFinite() || lat !in -90.0..90.0 || lon !in -180.0..180.0)return false
    return try{c.startActivity(Intent(Intent.ACTION_VIEW,Uri.parse("geo:$lat,$lon?q=$lat,$lon")));true}catch(_:Exception){false}
}
@Composable fun EmergencyScreen(healthStatus:String,healthCheck:()->Unit){
    val c=LocalContext.current;val scope=rememberCoroutineScope();var notice by remember{mutableStateOf("")}
    var row by remember{mutableStateOf<BundleRow?>(null)};var tick by remember{mutableLongStateOf(wall())}
    var checked by remember{mutableStateOf<Pair<Manifest,List<Protocol>>?>(null)}
    var selected by remember{mutableStateOf<String?>(null)};var session by remember{mutableStateOf<Session?>(null)}
    var generation by remember{mutableLongStateOf(0)}
    LaunchedEffect(Unit){try{EmergencyRefresh.schedule(c);EmergencyDb.get(c).bundle().observe().catch{emit(null)}.collect{row=it}}catch(e:CancellationException){throw e}catch(_:Exception){row=null}}
    LaunchedEffect(Unit){while(true){tick=wall();delay(1000)}}
    // Only verify from local storage on background dispatcher; synchronous expiry and row checks also gate rendering.
    LaunchedEffect(row,tick){val t=effectiveTime(c,row);checked=withContext(Dispatchers.Default){t?.let{verified(row,it)}}}
    val effective=remember(row,tick){effectiveTime(c,row)}
    val active=checked?.takeIf{(m,_)->effective!=null && row?.high==m.no && row?.hash==m.hash && row?.manifest!=null && m.no>(row?.blocked?:0) && tick>= (row?.lastWall?:Long.MAX_VALUE) && effective>=m.issued && effective<m.expires}
    LaunchedEffect(active?.first?.no,active?.first?.hash){selected=null;session=null;generation++}
    val protocol=active?.second?.firstOrNull{it.id==selected}
    val current=if(protocol!=null && session!=null)runCatching{protocol.view(session!!)}.getOrNull() else null
    Column(Modifier.fillMaxSize().padding(20.dp).verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(12.dp)){
        Text("하늘빛 도서관 · 긴급 도움",style=MaterialTheme.typography.headlineSmall)
        Text("실제 긴급 상황에서는 앱 답변을 기다리지 말고 주변 성인과 신고기관에 도움을 요청하세요.")
        Button(onClick={if(!dial(c,"119"))notice="전화 앱을 열 수 없습니다. 다른 전화기나 주변 성인의 도움을 요청하세요."},modifier=Modifier.fillMaxWidth()){Text("119 신고 전화 화면 · 화재/구급")}
        Button(onClick={if(!dial(c,"112"))notice="전화 앱을 열 수 없습니다. 다른 전화기나 주변 성인의 도움을 요청하세요."},modifier=Modifier.fillMaxWidth()){Text("112 신고 전화 화면 · 경찰")}
        Text("주변의 믿을 수 있는 성인에게 도움이 필요하다고 알리세요. 전화 화면은 자동 신고가 아닙니다.")
        if(notice.isNotEmpty())Text(notice,color=MaterialTheme.colorScheme.error)
        HorizontalDivider();Text("검수 지침 (오프라인)",style=MaterialTheme.typography.titleLarge)
        if(active==null){Text("사용 가능한 승인 지침을 확인할 수 없습니다. 상세 행동은 표시하지 않습니다.")}
        else if(protocol==null){Text("서명 검증됨 · 만료: "+java.time.Instant.ofEpochSecond(active.first.expires).toString());Text("오프라인에서는 최신 회수를 즉시 확인할 수 없습니다.")
            active.second.forEach{p->OutlinedButton(onClick={if(effectiveTime(c,row)?.let{it in active.first.issued until active.first.expires}==true){selected=p.id;session=p.start();generation++}},modifier=Modifier.fillMaxWidth()){Text(p.title)}}
        }else if(current==null){Text("이 지침의 다음 단계를 확인할 수 없습니다. 기본 도움 요청을 이용하세요.");Button(onClick={selected=null;session=null;generation++}){Text("다시 선택")}}
        else{val (state,q)=current;Text(protocol.steps.getValue(state.step).text);if(q!=null){Text(q.text,style=MaterialTheme.typography.titleMedium)
                val renderedGeneration=generation;val rev=state.revision
                q.choices.forEach{choice->OutlinedButton(onClick={
                    val s=session;val at=effectiveTime(c,row);val mf=active?.first;if(generation==renderedGeneration && s!=null && s.revision==rev && mf!=null && at!=null && at in mf.issued until mf.expires && row?.high==mf.no && mf.no>(row?.blocked?:0)){
                        session=runCatching{protocol.answer(s,rev,q.id,choice.id)}.getOrNull();generation++
                    }else{selected=null;session=null;generation++}
                },modifier=Modifier.fillMaxWidth()){Text(choice.label)}}}
            protocol.sources.forEach{Text(it,style=MaterialTheme.typography.bodySmall)}
            OutlinedButton(onClick={selected=null;session=null;generation++}){Text("응답 정정 / 처음부터 선택")}
        }
        OutlinedButton(onClick={scope.launch{try{EmergencyRefresh.schedule(c);notice="연결 가능한 경우 지침 갱신을 요청했습니다."}catch(_:Exception){notice="갱신할 수 없습니다."}}}){Text("승인 지침 갱신 요청")}
        HorizontalDivider();LiveHelp{notice=it}
        HorizontalDivider();Text("개발 서버 확인: $healthStatus");OutlinedButton(onClick=healthCheck){Text("서버 연결 확인")}
        Text("개발용 앱 · 실제 교육 및 상세 지침 공개 전 전문가 검수와 기기 검증 필요",style=MaterialTheme.typography.bodySmall)
    }
}
@Composable private fun LiveHelp(onNotice:(String)->Unit){
    val c=LocalContext.current;val scope=rememberCoroutineScope();var liveTick by remember{mutableLongStateOf(wall())};LaunchedEffect(Unit){while(true){liveTick=wall();delay(1000)}};var regionSearch by remember{mutableStateOf("")};var regions by remember{mutableStateOf<List<Pair<String,String>>>(emptyList())};var selected by remember{mutableStateOf<Pair<String,String>?>(null)}
    var result by remember{mutableStateOf<JSONObject?>(null)};var busy by remember{mutableStateOf(false)};var message by remember{mutableStateOf("지역을 직접 선택하세요. 위치 권한은 필요하지 않습니다.")};var requestNo by remember{mutableIntStateOf(0)}
    Text("AED · 대피시설 · 재난정보",style=MaterialTheme.typography.titleLarge)
    OutlinedTextField(value=regionSearch,onValueChange={regionSearch=it;selected=null;result=null;regions=emptyList();requestNo++;busy=false},label={Text("지역명 검색")},singleLine=true,modifier=Modifier.fillMaxWidth())
    OutlinedButton(enabled=!busy && regionSearch.isNotBlank(),onClick={busy=true;val n=++requestNo;scope.launch{try{val a=GuestHttp.data("regions",mapOf("q" to regionSearch.take(64),"limit" to "20")).getJSONArray("items");if(n==requestNo){regions=(0 until a.length()).map{val r=a.getJSONObject(it);r.getString("code") to r.getString("name")};message=if(regions.isEmpty())"검색 결과를 확인할 수 없습니다." else "공식 지역을 선택하세요."}}catch(e:CancellationException){throw e}catch(_:Exception){if(n==requestNo)message="지역 조회 불가"}finally{if(n==requestNo)busy=false}}}){Text("지역 검색")}
    regions.forEach{r->OutlinedButton(onClick={selected=r;result=null;message="선택: ${r.second}";requestNo++;busy=false}){Text(r.second)}}
    if(selected!=null){listOf("AED" to "locations/aed","민방위 대피시설" to "locations/shelters","지진 옥외대피장소" to "locations/shelters","재난문자" to "disasters").forEach{(label,path)->
        OutlinedButton(enabled=!busy,onClick={busy=true;result=null;val n=++requestNo;val params=mutableMapOf("region_code" to selected!!.first,"limit" to "20");if(path=="locations/shelters")params["disaster_type"]=if(label.startsWith("민방위"))"civil_defense" else "earthquake";scope.launch{try{val r=GuestHttp.data(path,params);if(n==requestNo){result=r;message=label}}catch(e:CancellationException){throw e}catch(_:Exception){if(n==requestNo)message="$label 조회 불가"}finally{if(n==requestNo)busy=false}}},modifier=Modifier.fillMaxWidth()){Text(label)}
    }}
    Text(message);val r=result
    if(r!=null){val meta=r.optJSONObject("status");val status=meta?.optString("freshness")?:"unavailable";val expiry=runCatching{java.time.Instant.parse(meta?.optString("expires_at")?:"").epochSecond}.getOrNull();val fetched=runCatching{java.time.Instant.parse(meta?.optString("fetched_at")?:"").epochSecond}.getOrNull();val hardAge=if(message=="재난문자")900L else 259200L;val freshness=when{fetched==null || expiry==null || liveTick<fetched || liveTick-fetched>=hardAge->"unavailable";status=="fresh" && liveTick>=expiry->"stale";status in setOf("fresh","stale")->status;else->"unavailable"}
        Text(when(freshness){"fresh"->"최근 조회 · 현장 상태와 다를 수 있음";"stale"->"오래된 정보 · 최신 상태 확인 필요";else->"조회 불가"});Text("갱신 시각: "+(meta?.optString("fetched_at")?:"미확인"));meta?.optJSONObject("source")?.let{Text(it.optString("agency")+" · "+it.optString("source_url"))}
        val a=r.optJSONArray("items");if(freshness in setOf("fresh","stale") && a!=null){if(a.length()==0)Text("조회된 자료가 없습니다. 위험이 없음을 의미하지 않습니다.")
            for(i in 0 until minOf(a.length(),20)){val item=a.optJSONObject(i)?:continue;Text(item.optString("name",item.optString("body","자료")));if(item.has("address"))Text(item.optString("address","주소 미확인"));if(item.has("issued_at"))Text(item.optString("issued_at"));val coord=item.optJSONObject("coordinates");if(coord!=null){Text("시설 접근 가능 여부: "+item.optString("availability","unknown"));OutlinedButton(onClick={if(!map(c,coord.optDouble("latitude"),coord.optDouble("longitude")))onNotice("지도 앱을 열 수 없습니다.")}){Text("시설 위치 지도 앱에서 보기")}}}
        }
    }
}
