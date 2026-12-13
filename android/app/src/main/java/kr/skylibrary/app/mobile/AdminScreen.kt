package kr.skylibrary.app.mobile

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import org.json.JSONArray
import org.json.JSONObject

/** Development-only internal contract form. Authorization is exclusively enforced by server RBAC/MFA. */
@Composable fun AdminScreen(vm:MobileViewModel){
    val ctx=LocalContext.current;val user by vm.user.collectAsStateWithLifecycle();val a=action(vm)
    val roles=user?.strings("roles")?:emptyList();val privileged=roles.any{it in setOf("CONTENT_EDITOR","CONTENT_REVIEWER","ADMIN","SUPER_ADMIN")}
    val all=remember{runCatching{JSONArray(ctx.assets.open("task15_routes.json").bufferedReader().use{it.readText()}).let{ar->(0 until ar.length()).map{ar.getJSONObject(it)}}}.getOrDefault(emptyList())}
    val schemas=remember{runCatching{JSONObject(ctx.assets.open("task20_draft_schemas.json").bufferedReader().use{it.readText()})}.getOrDefault(JSONObject())}
    var typed by remember{mutableStateOf(true)}
    // No release record can be created before TASK-19. No generic arbitrary URL field.
    val routes=all.filter{r->r.str("path").startsWith("admin/")&&r.str("operation")!="app_release"&&adminRouteAllowed(r.str("access"),roles)}
    var group by remember{mutableStateOf("videos")};var selected by remember{mutableStateOf<JSONObject?>(null)};var id by remember{mutableStateOf("")};var payload by remember{mutableStateOf("{}")};var q by remember{mutableStateOf("")};var cursor by remember{mutableStateOf("")};var response by remember{mutableStateOf("")};var confirm by remember{mutableStateOf(false)};var reauth by remember{mutableStateOf("")};var password by remember{mutableStateOf("")};var mfa by remember{mutableStateOf("")};var prior by remember{mutableStateOf<Pair<String,String>?>(null)}
    fun reset(r:JSONObject?){selected=r;payload="{}";id="";q="";cursor="";response="";prior=null;reauth="";password="";mfa="";typed=true}
    fun call(){val route=selected?:return;a.run{val m=route.str("method");val path=route.str("path").replace("{id}",if(route.str("path").contains("{id}"))uuid(id)else "");val b=if(route.str("schema").isNotBlank())JSONObject(payload)else null
        require(payload.length<=1_000_000);route.strings("required").forEach{require(b?.has(it)==true)}
        val params=mutableMapOf<String,String>();if("q" in route.strings("query")&&q.isNotBlank())params["q"]=q;if("cursor" in route.strings("query")&&cursor.isNotBlank())params["cursor"]=cursor
        val signature="$m|$path|${b?.toString()}";val key=if(route.optBoolean("idem")){prior?.takeIf{it.first==signature}?.second?:idem().also{prior=signature to it}}else null
        val r=vm.api.request(m,path,params,payload=b,auth=true,idempotency=key,extra=if(route.optBoolean("reauth"))mapOf("X-Reauth-Token" to reauth)else emptyMap());response=redacted(r).toString(2);cursor=r.str("next_cursor");reauth="";if(m!="GET")prior=null
    }}
    Panel{Title("관리자 · 내부 개발용");Text("실제 전문가 증빙 없는 승인 금지. 서버의 개발 제한, RBAC, MFA, 독립 검수 및 봉인 조건은 해제하지 않습니다.",color=MaterialTheme.colorScheme.error)
        if(!privileged){Text("관리자 권한이 있는 테스트 계정으로 로그인해야 합니다.");return@Panel}
        Text("현재 권한: ${roles.joinToString()} · 서버에서 최종 검증")
        listOf("videos" to "교육 영상","quizzes" to "퀴즈","simulations" to "모의훈련","emergency" to "긴급 지침·번들","rag" to "RAG 문서·인덱스","card-news" to "카드뉴스","content" to "검수·봉인·공개·회수·신고","jobs" to "작업 상태","users" to "사용자","invites" to "관리자 초대","audit-logs" to "감사 로그","integrations" to "외부 연동","system" to "시스템 상태").forEach{(k,l)->LinkBtn(if(group==k)"✓ $l" else l,!a.busy){group=k;reset(null)}}
        routes.filter{it.str("path").split('/').getOrNull(1)==group}.forEach{r->LinkBtn("${r.str("method")} · ${r.str("operation")}",!a.busy){reset(r)}}
        selected?.let{r->Title(r.str("operation"));Text("${r.str("method")} /api/v1/${r.str("path")}");if(r.str("path").contains("{id}"))Field("대상 UUID",id,{id=it});if("q" in r.strings("query"))Field("검색어",q,{q=it});if("cursor" in r.strings("query"))Field("페이지 커서",cursor,{cursor=it})
            if(r.str("schema").isNotBlank()){Text("요청 형식: ${r.str("schema")} · 필수: ${r.strings("required").joinToString()}")
                if(schemas.has(r.str("schema"))){
                    if(r.str("method")=="PATCH")LinkBtn("현재 초안 및 버전 불러오기",!a.busy&&id.isNotBlank()){a.run{val detail=vm.api.request("GET",r.str("path").replace("{id}",uuid(id)),auth=true);val draft=detail.getJSONObject("draft");val props=schemas.getJSONObject(r.str("schema")).getJSONObject("properties");val cleaned=JSONObject();props.keys().forEach{k->if(draft.has(k))cleaned.put(k,draft.opt(k))};cleaned.put("expected_version_id",detail.getJSONObject("version").str("version_id"));payload=cleaned.toString();prior=null}}
                    LinkBtn(if(typed)"JSON 직접 편집" else "구조화 필드 편집",!a.busy){if(typed||runCatching{JSONObject(payload)}.isSuccess)typed=!typed}
                    if(typed){val parsed=runCatching{JSONObject(payload)}.getOrNull();if(parsed==null)Text("JSON 오류: 직접 편집에서 고쳐 주세요.")else StructuredDraftEditor(schemas,r.str("schema"),parsed){payload=it.toString()}}
                    else Field("계약에 맞는 JSON",payload,{payload=it},multi=true)
                }else Field("계약에 맞는 JSON (합성 시험 또는 검증 증빙만)",payload,{payload=it},multi=true)
            }
            if(r.optBoolean("reauth")){Field("비밀번호",password,{password=it},secret=true);Field("MFA 코드",mfa,{mfa=it},secret=true);LinkBtn("중요 작업 재인증",!a.busy){a.run{val act=if(r.str("operation")=="admin_invite")"create_invite" else "change_roles";reauth=vm.api.request("POST","auth/reauth",payload=obj("password" to password,"action" to act,"mfa_code" to mfa),auth=true).str("reauth_token");password="";mfa=""}};Text(if(reauth.isNotBlank())"재인증 완료" else "재인증 필요")}
            Btn("${if(r.str("method")=="GET")"조회" else "변경 요청"}",!a.busy){if(r.str("method")=="GET")call()else confirm=true}
            if(confirm)AlertDialog(onDismissRequest={confirm=false},title={Text("관리자 변경 확인")},text={Text("실제 DB에 변경 요청을 보냅니다. 증빙과 대상 버전을 확인했습니까?")},confirmButton={TextButton(onClick={confirm=false;call()}){Text("요청")}},dismissButton={TextButton(onClick={confirm=false}){Text("취소")}})
        }
        if(response.isNotBlank()){Text("서버 응답 (민감 필드 제외)");Text(response)};ActionStatus(a)
    }
}
private fun redacted(input:JSONObject):JSONObject=JSONObject().apply{val keys=input.keys();while(keys.hasNext()){val k=keys.next();val v=input.opt(k);if(k.lowercase().contains("password")||k.lowercase().contains("token")||k.lowercase().contains("secret")||k.lowercase().contains("provisioning")||k=="code"&&input.has("expires_at")||k=="payload_base64")put(k,"[보호됨]")else put(k,when(v){is JSONObject->redacted(v);is JSONArray->JSONArray().apply{for(i in 0 until v.length()){val item=v.opt(i);put(if(item is JSONObject)redacted(item)else item)}};else->v?:JSONObject.NULL})}}
