package kr.skylibrary.app.mobile

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import org.json.JSONArray
import org.json.JSONObject

@Composable fun AccountScreen(vm:MobileViewModel,onDone:()->Unit){
    val a=action(vm);val api=vm.api;val user by vm.user.collectAsStateWithLifecycle();val context=LocalContext.current
    var mode by remember{mutableStateOf("login")};var name by remember{mutableStateOf("")};var email by remember{mutableStateOf("")};var password by remember{mutableStateOf("")};var confirmation by remember{mutableStateOf("")};var display by remember{mutableStateOf("")};var code by remember{mutableStateOf("")};var challenge by remember{mutableStateOf("")};var grant by remember{mutableStateOf("")};var policies by remember{mutableStateOf<List<JSONObject>>(emptyList())};val accepted=remember{mutableStateMapOf<String,Boolean>()};var check by remember{mutableStateOf("")}
    fun switch(to:String){mode=to;password="";confirmation="";code="";challenge="";grant="";accepted.clear();policies=emptyList();check=""}
    Panel{
        Title("계정 · 개발용")
        Text("실제 학생의 정보는 입력하지 마세요. 서버가 허용한 합성 테스트 계정만 사용할 수 있습니다.",color=MaterialTheme.colorScheme.error)
        if(user!=null){Text("${user!!.str("display_name")} · 로그인됨");Btn("로그아웃",!a.busy){a.run{try{vm.logout()}finally{switch("login")}}};LinkBtn("내 정보 관리",true,onDone)}
        else{
            Row(horizontalArrangement=Arrangement.SpaceEvenly){TextButton(onClick={switch("login")},enabled=!a.busy){Text("로그인")};TextButton(onClick={switch("register")},enabled=!a.busy){Text("회원가입")};TextButton(onClick={switch("reset")},enabled=!a.busy){Text("비밀번호 찾기")}}
            if(mode=="login"){
                Field("아이디",name,{name=it});Field("비밀번호",password,{password=it},secret=true)
                Btn("로그인",!a.busy&&name.isNotBlank()&&password.isNotBlank()){a.run{val r=api.request("POST","auth/login",payload=obj("username" to name,"password" to password));password="";val tokens=r.optJSONObject("tokens");if(tokens!=null){vm.login(tokens);onDone()}else{challenge=r.getJSONObject("mfa_challenge").str("challenge_id");mode="mfa"}}}
            }else if(mode=="mfa"){
                Field("관리자 MFA 6자리",code,{code=it},secret=true);Btn("추가 인증",!a.busy&&code.matches(Regex("[0-9]{6}"))){a.run{val r=api.request("POST","auth/mfa/verify",payload=obj("challenge_id" to challenge,"code" to code));code="";vm.login(r);onDone()}}
            }else if(mode=="register"){
                Field("이름",display,{display=it});Field("아이디",name,{name=it});LinkBtn("아이디 중복 확인",!a.busy){a.run{val r=api.request("POST","auth/check-id",payload=obj("username" to name));check=if(r.optBoolean("available"))"사용 가능" else "사용 불가 또는 확인 필요"}};if(check.isNotBlank())Text(check)
                Field("이메일",email,{email=it;challenge="";grant=""});LinkBtn("이메일 확인 및 인증번호 요청",!a.busy&&email.isNotBlank()){a.run{api.request("POST","auth/check-email",payload=obj("email" to email));challenge=api.request("POST","auth/email/send",payload=obj("email" to email,"purpose" to "register")).str("challenge_id");grant=""}}
                Field("인증번호",code,{code=it},secret=true);LinkBtn("인증번호 검증",!a.busy&&challenge.isNotBlank()){a.run{grant=api.request("POST","auth/email/verify",payload=obj("challenge_id" to challenge,"code" to code)).str("verification_grant");code=""}};if(grant.isNotBlank())Text("인증 확인됨 (유효기간 내 가입)")
                Field("비밀번호 (8자 이상, 대소문자·특수문자)",password,{password=it},secret=true);Field("비밀번호 확인",confirmation,{confirmation=it},secret=true)
                LinkBtn("서버 개인정보 정책 불러오기",!a.busy){a.run{policies=api.request("GET","policies").rows();accepted.clear()}}
                policies.forEach{p->Text("${p.str("policy_type")} · ${p.str("version")}");LinkBtn("정책 원문 열기"){openHttps(context,p.str("document_url"))};Row{Checkbox(checked=accepted[p.str("id")]==true,onCheckedChange={accepted[p.str("id")]=it});Text("원문을 읽고 동의합니다.")}}
                Btn("테스트 회원가입",!a.busy&&grant.isNotBlank()&&password==confirmation&&policies.isNotEmpty()&&policies.all{accepted[it.str("id")]==true}){a.run{val consents=JSONArray();policies.forEach{consents.put(obj("policy_version_id" to it.str("id"),"decision" to "accepted"))};api.request("POST","auth/register",payload=obj("username" to name,"display_name" to display,"email" to email,"password" to password,"password_confirmation" to confirmation,"verification_grant" to grant,"consents" to consents));switch("login")}}
            }else if(mode=="reset"){
                Field("테스트 이메일",email,{email=it});Btn("재설정 메일 요청",!a.busy){a.run{api.request("POST","auth/password/forgot",payload=obj("email" to email))}}
                Field("메일에서 받은 재설정 토큰",code,{code=it},secret=true);Field("새 비밀번호",password,{password=it},secret=true);Btn("비밀번호 재설정",!a.busy&&code.isNotBlank()){a.run{api.request("POST","auth/password/reset",payload=obj("reset_token" to code,"new_password" to password));switch("login")}}
            }
        }
        ActionStatus(a)
    }
}

@Composable fun ProfileScreen(vm:MobileViewModel,goAccount:()->Unit){
    val a=action(vm);val user by vm.user.collectAsStateWithLifecycle();val grade by vm.grade.collectAsStateWithLifecycle();val api=vm.api
    var display by remember{mutableStateOf("")};var password by remember{mutableStateOf("")};var nextPassword by remember{mutableStateOf("")};var mfa by remember{mutableStateOf("")};var invite by remember{mutableStateOf("")};var enroll by remember{mutableStateOf<JSONObject?>(null)};var confirmDelete by remember{mutableStateOf(false)};val deletion by vm.deletion.collectAsStateWithLifecycle();var newEmail by remember{mutableStateOf("")};var emailChallenge by remember{mutableStateOf("")};var emailCode by remember{mutableStateOf("")};var emailGrant by remember{mutableStateOf("")}
    Panel{Title("마이페이지")
        if(user==null){Text("로그인이 필요합니다.");Btn("계정 화면",true,goAccount)}else{
            Text("${user!!.str("display_name")} · ${user!!.str("username")}");Text("권한: ${user!!.strings("roles").joinToString()}")
            Field("새 이름",display,{display=it});LinkBtn("이름 변경",!a.busy&&display.isNotBlank()){a.run{api.request("PATCH","users/me",payload=obj("display_name" to display),auth=true);vm.loadUser();display=""}}
            Field("새 이메일",newEmail,{newEmail=it;emailChallenge="";emailGrant=""});LinkBtn("변경 이메일 인증 요청",!a.busy&&newEmail.isNotBlank()){a.run{emailChallenge=api.request("POST","auth/email/send",payload=obj("email" to newEmail,"purpose" to "change_email"),auth=true).str("challenge_id")}}
            Field("이메일 인증번호",emailCode,{emailCode=it},secret=true);LinkBtn("변경 이메일 검증",!a.busy&&emailChallenge.isNotBlank()){a.run{emailGrant=api.request("POST","auth/email/verify",payload=obj("challenge_id" to emailChallenge,"code" to emailCode),auth=true).str("verification_grant");emailCode=""}};LinkBtn("이메일 변경 및 재로그인",!a.busy&&emailGrant.isNotBlank()){a.run{api.request("PATCH","users/me",payload=obj("email" to newEmail,"verification_grant" to emailGrant),auth=true);emailGrant="";vm.clear()}}
            Title("학년 설정");GRADES.forEach{(k,label)->LinkBtn(if(grade==k)"✓ $label" else label,!a.busy){a.run{api.request("PATCH","users/me/settings",payload=obj("grade_code" to k),auth=true);vm.chooseGrade(k)}}}
            LinkBtn("서버 설정 확인",!a.busy){a.run{api.request("GET","users/me/settings",auth=true).str("grade_code").takeIf{it in GRADES}?.let{vm.chooseGrade(it)}}}
            HorizontalDivider();Field("현재 비밀번호 / 중요 작업 재인증",password,{password=it},secret=true);Field("새 비밀번호",nextPassword,{nextPassword=it},secret=true);LinkBtn("비밀번호 변경",!a.busy&&nextPassword.isNotBlank()){a.run{api.request("POST","auth/password/change",payload=obj("current_password" to password,"new_password" to nextPassword),auth=true);password="";nextPassword="";vm.clear()}}
            Field("관리자 초대 코드",invite,{invite=it},secret=true);LinkBtn("관리자 초대 수락",!a.busy&&invite.isNotBlank()){a.run{api.request("POST","auth/admin-invites/accept",payload=obj("code" to invite),auth=true);invite="";vm.clear()}}
            Field("MFA 코드 (등록 또는 재인증)",mfa,{mfa=it},secret=true)
            LinkBtn("MFA 등록 요청",!a.busy&&password.isNotBlank()){a.run{val r=api.request("POST","auth/reauth",payload=obj("password" to password,"action" to "mfa_setup"),auth=true);enroll=api.request("POST","auth/mfa/setup",payload=null,auth=true,extra=mapOf("X-Reauth-Token" to r.str("reauth_token")));password=""}}
            enroll?.let{e->Text("인증 앱에 직접 등록하세요. 화면을 공유하지 마세요.");Text(e.str("provisioning_uri"));LinkBtn("MFA 등록 확인",!a.busy){a.run{api.request("POST","auth/mfa/confirm",payload=obj("challenge_id" to e.str("challenge_id"),"code" to mfa),auth=true);enroll=null;mfa="";vm.clear()}}}
            LinkBtn("회원 탈퇴 요청",!a.busy){confirmDelete=true}
            if(confirmDelete)AlertDialog(onDismissRequest={confirmDelete=false},title={Text("계정 접근 차단 및 삭제 요청")},text={Text("삭제 요청은 즉시 계정을 차단합니다. 최종 데이터 파기 완료와는 다릅니다.")},confirmButton={TextButton(onClick={confirmDelete=false;a.run{val r=api.request("POST","auth/reauth",payload=obj("password" to password,"action" to "delete_account","mfa_code" to mfa.takeIf{it.isNotBlank()}),auth=true);val d=api.request("DELETE","users/me",payload=obj("reauth_token" to r.str("reauth_token")),auth=true,idempotency=idem());vm.rememberDeletion(d.str("receipt_token"),d.str("status"));password="";mfa="";vm.clear()}}){Text("삭제 요청")}},dismissButton={TextButton(onClick={confirmDelete=false}){Text("취소")}})
            Btn("로그아웃",!a.busy){a.run{vm.logout()}}
        }
        deletion?.let{d->Text("삭제 진행: ${d.second} (이 앱 실행 중에만 접수 정보 유지)");LinkBtn("삭제 상태 확인",!a.busy){a.run{vm.refreshDeletion()}}}
        ActionStatus(a)
    }
}
