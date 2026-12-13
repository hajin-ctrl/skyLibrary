package kr.skylibrary.app

import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import kr.skylibrary.app.emergency.EmergencyScreen
import kr.skylibrary.app.mobile.*

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState:Bundle?){super.onCreate(savedInstanceState)
        // Internal development screens may display test account information or MFA enrollment secrets.
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        setContent{MaterialTheme(colorScheme=lightColorScheme(primary=Color(0xFF245D8A),onPrimary=Color.White,secondary=Color(0xFF356F95),background=Color(0xFFF1F8FF),surface=Color.White,onSurface=Color(0xFF19334A),error=Color(0xFFB3261E))){SkyApp()}}
    }
}
@Composable private fun SkyApp(vm:MobileViewModel=viewModel()){
    var screen by rememberSaveable{mutableStateOf("home")};var startup by rememberSaveable{mutableStateOf(true)};val user by vm.user.collectAsStateWithLifecycle();val health by vm.health.collectAsStateWithLifecycle();val config by vm.config.collectAsStateWithLifecycle()
    fun navigate(to:String){screen=to;startup=false}
    BackHandler(screen!="home"){navigate("home")}
    Surface(Modifier.fillMaxSize()){Column(Modifier.fillMaxSize().systemBarsPadding()){
        Row(Modifier.fillMaxWidth().padding(horizontal=8.dp),horizontalArrangement=Arrangement.spacedBy(6.dp)){
            OutlinedButton(onClick={navigate("home")},modifier=Modifier.weight(1f).heightIn(min=48.dp)){Text("도서관 홈")}
            Button(onClick={navigate("emergency")},modifier=Modifier.weight(1f).heightIn(min=48.dp),colors=ButtonDefaults.buttonColors(containerColor=MaterialTheme.colorScheme.error)){Text("긴급 도움")}
        }
        // Discard any authenticated screen data when identity changes. Emergency access has no identity prerequisite.
        Box(Modifier.weight(1f)){key(screen,user?.str("id")){
            when(screen){
                "emergency"->EmergencyScreen(health,vm::check)
                "online-emergency"->OnlineEmergencyScreen(vm,{navigate("emergency")},{navigate("live")})
                "account"->AccountScreen(vm){navigate("profile")}
                "profile"->ProfileScreen(vm){navigate("account")}
                "learn"->LearningScreen(vm){navigate("account")}
                "history"->HistoryScreen(vm)
                "ai"->AiScreen(vm,{navigate("emergency")},{navigate("account")})
                "live"->LiveScreen(vm)
                "cards"->CardsScreen(vm)
                "admin"->AdminScreen(vm)
                else->HomeScreen(vm,health,config,user,{navigate(it)},{startup=true})
            }
        }}
    }}
    if(startup)AirPopup(vm,{startup=false},{navigate("emergency")})
}
@Composable private fun HomeScreen(vm:MobileViewModel,health:String,config:org.json.JSONObject?,user:org.json.JSONObject?,go:(String)->Unit,popup:()->Unit){
    val a=action(vm);var update by remember{mutableStateOf("")};val grade by vm.grade.collectAsStateWithLifecycle();val deletion by vm.deletion.collectAsStateWithLifecycle()
    Panel{Title("하늘빛 도서관");Text("안전한 하루를 만드는 작은 배움",style=MaterialTheme.typography.titleMedium);Text("개발용 · 실제 학생 정보 입력 및 미검수 콘텐츠 공개 금지",color=MaterialTheme.colorScheme.error)
        Card(Modifier.fillMaxWidth(),colors=CardDefaults.cardColors(containerColor=Color(0xFFE2F1FC))){Column(Modifier.padding(16.dp)){Text("${user?.str("display_name")?:"비회원"} · ${GRADES[grade]}");Text(health);Text(if(config==null)"서버 정책 확인 불가" else "운영 공개 제한 유지")}}
        Btn("안전교육 · 영상 · 퀴즈 · 모의훈련"){go("learn")};Btn("AI 안전 질문"){go("ai")};Btn("온라인 긴급 상황 확인"){go("online-emergency")};Btn("AED · 대피시설 · 재난 · 감염병"){go("live")};Btn("오늘의 안전 카드뉴스"){go("cards")};LinkBtn("오늘의 미세먼지·경보 팝업",true,popup);Btn("학습 및 훈련 기록"){go("history")};Btn("계정 · 내 정보"){go(if(user==null)"account" else "profile")}
        if(deletion!=null)LinkBtn("삭제 요청 상태"){go("profile")}
        if(user?.strings("roles")?.any{it in setOf("CONTENT_EDITOR","CONTENT_REVIEWER","ADMIN","SUPER_ADMIN")}==true)LinkBtn("관리자 내부 개발 화면"){go("admin")}
        HorizontalDivider();LinkBtn("서버 연결 확인"){vm.check()};LinkBtn("배포 버전 확인",!a.busy){a.run{update="";try{val r=vm.api.request("GET","app/version");update="배포 버전 ${r.str("version_name")} · APK 다운로드는 검증된 배포 이후 지원"}catch(e:ApiFailure){if(e.status==404)update="승인된 배포 버전 없음" else throw e}}};if(update.isNotBlank())Text(update);ActionStatus(a)
    }
}
