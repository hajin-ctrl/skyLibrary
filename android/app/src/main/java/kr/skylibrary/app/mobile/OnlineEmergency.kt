package kr.skylibrary.app.mobile

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalContext
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import org.json.JSONObject
import kr.skylibrary.app.emergency.dial

/** Online responses are only displayed following fresh, matching server validation. No LLM action generation. */
@Composable fun OnlineEmergencyScreen(vm:MobileViewModel,offline:()->Unit,live:()->Unit){
    val a=action(vm);val api=vm.api;val context=LocalContext.current
    var input by remember{mutableStateOf("")};var reply by remember{mutableStateOf<JSONObject?>(null)};var scenarios by remember{mutableStateOf<List<JSONObject>>(emptyList())};var scenario by remember{mutableStateOf("")};var notice by remember{mutableStateOf("")};var expires by remember{mutableLongStateOf(0)};var tick by remember{mutableLongStateOf(android.os.SystemClock.elapsedRealtime())}
    fun clear(){reply=null;expires=0;input=""}
    fun accept(r:JSONObject){if(r.str("mode")=="approved_protocol"&&r.str("protocol_version_id").isNotBlank()&&r.rows("sources").isNotEmpty()&&r.str("approved_text").isNotBlank()){reply=r;expires=android.os.SystemClock.elapsedRealtime()+15000;tick=android.os.SystemClock.elapsedRealtime()}else{clear();notice="사용 가능한 승인 지침이 없습니다. 아래 기본 도움 요청을 이용하세요."}}
    LaunchedEffect(Unit){while(true){tick=android.os.SystemClock.elapsedRealtime();if(expires!=0L&&tick>=expires){clear();notice="온라인 지침의 최신 상태를 다시 확인해야 합니다."};delay(500)}}
    Panel{Title("온라인 긴급 도움");Text("실제 긴급 상황에서는 응답을 기다리지 말고 신고기관과 주변 성인의 도움을 요청하세요.")
        Btn("119 신고 전화 화면"){if(!dial(context,"119"))notice="전화 앱을 열 수 없습니다. 주변 성인 또는 다른 전화기의 도움을 요청하세요."};Btn("112 신고 전화 화면"){if(!dial(context,"112"))notice="전화 앱을 열 수 없습니다. 주변 성인 또는 다른 전화기의 도움을 요청하세요."};Text("주변의 믿을 수 있는 성인에게 도움이 필요하다고 알리세요.");LinkBtn("오프라인 도움·검수 지침",true,offline);LinkBtn("AED·대피시설·재난정보",true,live)
        HorizontalDivider();Text("승인 지침 확인");LinkBtn("승인 상황 목록",!a.busy){a.run{clear();scenarios=api.request("GET","emergency/scenarios").rows();notice=if(scenarios.isEmpty())"승인 지침이 없습니다." else "상황을 선택하세요."}}
        scenarios.forEach{s->LinkBtn(s.str("title"),!a.busy){a.run{clear();scenario=uuid(s.str("content_id"));accept(api.request("POST","emergency/analyze",payload=obj("scenario_id" to scenario)))}}}
        Field("현재 상황 (개인정보 없이 간단히)",input,{input=it},multi=true);Btn("상황 확인",!a.busy&&input.isNotBlank()){a.run{val message=input.take(2000);clear();scenario="";accept(api.request("POST","emergency/analyze",payload=obj("message" to message)))}}
        val r=reply?.takeIf{tick<expires}
        if(r!=null){
            Text(r.str("approved_text"));SourceRows(r)
            val q=r.optJSONObject("question")
            if(q!=null&&r.str("session_token").isNotBlank()){
                Text(q.str("approved_text"))
                q.rows("choices").forEach{c->LinkBtn(c.str("label"),!a.busy){a.run{
                    clear();accept(api.request("POST","emergency/respond",payload=obj("session_token" to r.str("session_token"),"revision" to r.getInt("revision"),"question_id" to q.str("id"),"option_id" to c.str("id"))))
                }}}
            }
            LinkBtn("이전 응답 정정 · 다시 시작",!a.busy){clear();notice="상황을 다시 선택하세요."}
        }
        Text(notice);ActionStatus(a)
    }
}
