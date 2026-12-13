package kr.skylibrary.app.mobile

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import org.json.JSONObject
import org.json.JSONArray
import java.io.IOException

@Composable fun LearningScreen(vm:MobileViewModel,goAccount:()->Unit){
    val api=vm.api;val a=action(vm);val grade by vm.grade.collectAsStateWithLifecycle();val user by vm.user.collectAsStateWithLifecycle()
    var kind by rememberSaveable{mutableStateOf("education/videos")};var query by rememberSaveable{mutableStateOf("")};var category by rememberSaveable{mutableStateOf("")};var parent by rememberSaveable{mutableStateOf("")}
    var categories by remember{mutableStateOf<List<JSONObject>>(emptyList())};var catCursor by remember{mutableStateOf("")};var results by remember{mutableStateOf<List<JSONObject>>(emptyList())};var cursor by remember{mutableStateOf("")};var loaded by remember{mutableStateOf(false)};var detail by remember{mutableStateOf<JSONObject?>(null)}
    fun invalidate(){results=emptyList();cursor="";loaded=false;detail=null}
    suspend fun loadCategories(p:String,more:Boolean=false){val q=mutableMapOf("grade_code" to grade,"limit" to "50");if(p.isNotBlank())q["parent_id"]=p;if(more&&catCursor.isNotBlank())q["cursor"]=catCursor;val r=api.request("GET","education/categories",q);categories=(if(more)categories else emptyList())+r.rows();catCursor=r.str("next_cursor")}
    fun loadList(more:Boolean){a.run{val q=mutableMapOf("grade_code" to grade,"limit" to "20");if(category.isNotBlank())q["category_id"]=category;if(query.isNotBlank())q["q"]=query;if(more&&cursor.isNotBlank())q["cursor"]=cursor;val r=api.request("GET",kind,q);results=(if(more)results else emptyList())+r.rows();cursor=r.str("next_cursor");loaded=true}}
    if(detail!=null){val d=detail!!;when(kind){"education/videos"->VideoScreen(vm,d,{detail=null},goAccount);"quizzes"->QuizScreen(vm,d,{detail=null},goAccount);else->SimulationScreen(vm,d,{detail=null},goAccount)};return}
    Panel{Title("안전교육 도서관");Text("학년별 공식 검수 자료만 표시합니다.")
        GRADES.forEach{(code,label)->LinkBtn(if(code==grade)"✓ $label" else label,!a.busy){vm.chooseGrade(code);category="";parent="";categories=emptyList();catCursor="";invalidate()}}
        Title("대·중·소분류");LinkBtn("대분류부터 조회",!a.busy){a.run{parent="";category="";invalidate();loadCategories("")}}
        categories.forEach{c->LinkBtn("${if(c.str("id")==category)"✓ " else ""}${c.optInt("depth")}단계 · ${c.str("label")}",!a.busy){a.run{category=uuid(c.str("id"));invalidate();if(c.optInt("depth")<3){parent=category;loadCategories(parent)}else{categories=emptyList();catCursor=""}}}}
        if(catCursor.isNotBlank())LinkBtn("분류 더 보기",!a.busy){a.run{loadCategories(parent,true)}}
        if(category.isNotBlank())Text("선택한 분류와 하위 자료를 검색합니다.")
        Row{listOf("education/videos" to "영상","quizzes" to "퀴즈","simulations" to "훈련").forEach{(k,label)->TextButton(onClick={kind=k;invalidate()},enabled=!a.busy){Text(if(k==kind)"✓ $label" else label)}}}
        Field("제목 검색",query,{query=it;invalidate()});Btn("자료 조회",!a.busy){loadList(false)}
        if(loaded&&results.isEmpty())Text("조건에 맞는 공개 자료가 없습니다.")
        results.forEach{r->LinkBtn(r.str("title"),!a.busy){a.run{detail=api.request("GET","$kind/${uuid(r.str("content_id"))}")}}}
        if(cursor.isNotBlank())LinkBtn("더 보기",!a.busy){loadList(true)}
        if(user==null)Text("학습 기록·채점·훈련 저장은 테스트 로그인 후 이용할 수 있습니다.")
        ActionStatus(a)
    }
}

@Composable fun QuizScreen(vm:MobileViewModel,quiz:JSONObject,back:()->Unit,goAccount:()->Unit){
    val api=vm.api;val a=action(vm);val context=LocalContext.current;val user by vm.user.collectAsStateWithLifecycle();var queued by remember{mutableStateOf(false)};val answers=remember{mutableStateMapOf<String,String>()};var attempt by remember{mutableStateOf<JSONObject?>(null)};var result by remember{mutableStateOf<JSONObject?>(null)};var submitKey by remember{mutableStateOf("")};var submitBody by remember{mutableStateOf<JSONObject?>(null)}
    Panel{LinkBtn("목록으로",!a.busy,back);Title(quiz.str("title"));SourceRows(quiz)
        if(user==null){Text("채점 및 기록은 테스트 로그인 후 가능합니다.");Btn("로그인 화면",true,goAccount)}else if(attempt==null){Btn("퀴즈 시작",!a.busy){a.run{attempt=api.request("POST","quizzes/start",payload=obj("quiz_version_id" to uuid(quiz.str("version_id"))),auth=true,idempotency=idem())}}}
        if(attempt!=null&&result==null){quiz.rows("questions").forEach{q->Text(q.str("prompt"),style=MaterialTheme.typography.titleMedium);q.rows("choices").forEach{c->val qid=q.str("id");val cid=c.str("id");Row{RadioButton(selected=answers[qid]==cid,onClick={answers[qid]=cid},enabled=!a.busy&&submitBody==null);Text(c.str("label"))}}}
            Btn(if(submitBody==null)"제출하고 서버 채점" else "동일 제출 다시 확인",!a.busy&&answers.size==quiz.rows("questions").size){a.run{val at=attempt!!;if(submitBody==null){val arr=JSONArray();answers.forEach{(q,c)->arr.put(obj("question_id" to uuid(q),"choice_id" to uuid(c)))};submitBody=obj("result_id" to uuid(at.str("result_id")),"revision" to at.getInt("revision"),"answers" to arr);submitKey=idem()};try{result=api.request("POST","quizzes/submit",payload=submitBody,auth=true,idempotency=submitKey);queued=false}catch(e:IOException){val owner=user;queued=owner!=null&&ProgressQueue.enqueueAttempt(context,owner,"quizzes/submit",submitBody!!,submitKey);if(!queued)throw e}}}
        }
        if(queued)Text("시험 계정의 동일 제출 요청을 재전송 대기 중입니다. 서버 채점·학습 기록을 다시 확인하세요.")
        result?.let{r->Title("결과 ${r.str("score")} / ${r.str("max_score")}");r.rows("feedback").forEach{f->val q=quiz.rows("questions").firstOrNull{it.str("id")==f.str("question_id")};Text(q?.str("prompt")?:"문항");Text("선택: "+(q?.rows("choices")?.firstOrNull{it.str("id")==f.str("selected_choice_id")}?.str("label")?:"확인 불가"));Text("정답: "+(q?.rows("choices")?.firstOrNull{it.str("id")==f.str("correct_choice_id")}?.str("label")?:"확인 불가"));Text(f.str("explanation"))}}
        ReportButtons(vm,quiz.str("version_id"));ActionStatus(a)
    }
}

@Composable fun SimulationScreen(vm:MobileViewModel,scenario:JSONObject,back:()->Unit,goAccount:()->Unit){
    val api=vm.api;val a=action(vm);val context=LocalContext.current;val user by vm.user.collectAsStateWithLifecycle();var queued by remember{mutableStateOf(false)};var session by remember{mutableStateOf<JSONObject?>(null)};var outcome by remember{mutableStateOf<JSONObject?>(null)};var sessionId by rememberSaveable{mutableStateOf("")};var free by remember{mutableStateOf("")};var pending by remember{mutableStateOf<Triple<String,JSONObject,String>?>(null)}
    fun execute(path:String,payload:JSONObject){if(pending==null)pending=Triple(path,payload,idem());a.run{val p=pending!!;try{val r=api.request("POST",p.first,payload=p.second,auth=true,idempotency=p.third);if(p.first=="simulations/complete")outcome=r else{session=r;sessionId=r.str("id")};pending=null;free="";queued=false}catch(e:IOException){val owner=user;queued=owner!=null&&ProgressQueue.enqueueAttempt(context,owner,p.first,p.second,p.third);if(!queued)throw e}}}
    Panel{LinkBtn("목록으로",!a.busy,back);Title(scenario.str("title"));Text("교육용 모의훈련입니다. 실제 긴급 상황에서는 긴급 도움 화면을 이용하세요.");SourceRows(scenario)
        if(user==null){Btn("로그인 필요",true,goAccount)}else if(outcome==null){
            if(session==null){Btn("새 모의훈련 시작",!a.busy&&pending==null){execute("simulations/start",obj("scenario_version_id" to uuid(scenario.str("version_id"))))}}
            Field("이어할 훈련 세션 ID",sessionId,{sessionId=it});LinkBtn("서버에서 이어하기",!a.busy&&sessionId.isNotBlank()){a.run{val r=api.request("GET","simulations/sessions/${uuid(sessionId)}",auth=true);require(r.str("scenario_version_id")==scenario.str("version_id"));session=r;pending=null}}
            session?.let{s->Text("상태: ${s.str("status")}");if(s.str("feedback").isNotBlank())Text(s.str("feedback"));val step=s.optJSONObject("step");if(step!=null&&s.str("status")=="started"){
                Text(step.str("prompt"),style=MaterialTheme.typography.titleLarge)
                if(step.optBoolean("is_terminal")){Btn("훈련 완료 및 채점",!a.busy&&pending==null){execute("simulations/complete",obj("session_id" to s.str("id"),"revision" to s.getInt("revision")))}}
                else{step.rows("choices").forEach{c->LinkBtn(c.str("label"),!a.busy&&pending==null){execute("simulations/answer",obj("session_id" to s.str("id"),"step_id" to step.str("id"),"revision" to s.getInt("revision"),"choice_id" to c.str("id")))}};Field("검수 선택지와 일치하는 응답",free,{free=it});LinkBtn("응답 전송",!a.busy&&pending==null&&free.isNotBlank()){execute("simulations/answer",obj("session_id" to s.str("id"),"step_id" to step.str("id"),"revision" to s.getInt("revision"),"message" to free.take(2000)))}}
            }}
            if(queued)Text("시험 계정의 선택형 요청 재전송 대기 중입니다. 실제 다음 단계·점수는 서버에서만 확인합니다.")
            pending?.let{p->LinkBtn("동일 요청 다시 확인",!a.busy){execute(p.first,p.second)}}
        }
        outcome?.let{Title("훈련 결과");Text("점수: ${it.str("score")} / ${it.str("max_score")}");Text("서버 저장 완료")}
        ReportButtons(vm,scenario.str("version_id"));ActionStatus(a)
    }
}

@Composable fun ReportButtons(vm:MobileViewModel,version:String){val a=action(vm);var shown by remember{mutableStateOf(false)};LinkBtn("콘텐츠 오류 신고",!a.busy){shown=!shown};if(shown){Text("개인정보를 수집하지 않는 유형 선택 신고입니다.");listOf("broken_link" to "링크 오류","incorrect" to "내용 오류","unsafe" to "위험한 안내","other" to "기타").forEach{(r,l)->LinkBtn(l,!a.busy){a.run{vm.api.request("POST","content/reports",payload=obj("version_id" to uuid(version),"reason_code" to r));shown=false}}}};ActionStatus(a)}

@Composable fun HistoryScreen(vm:MobileViewModel){val a=action(vm);var path by remember{mutableStateOf("education/progress")};var records by remember{mutableStateOf<List<JSONObject>>(emptyList())};var cursor by remember{mutableStateOf("")};var loaded by remember{mutableStateOf(false)};val user by vm.user.collectAsStateWithLifecycle()
    fun fetch(more:Boolean){a.run{val q=mutableMapOf("limit" to "20");if(more)q["cursor"]=cursor;val r=vm.api.request("GET",path,q,auth=true);records=(if(more)records else emptyList())+r.rows();cursor=r.str("next_cursor");loaded=true}}
    Panel{Title("나의 학습 기록");if(user==null){Text("로그인이 필요합니다.")}else{listOf("education/progress" to "영상 진도","education/history" to "학습 이력","quizzes/history" to "퀴즈 결과","quizzes/wrong-answers" to "오답 해설","simulations/history" to "훈련 결과").forEach{(p,label)->LinkBtn(label,!a.busy){path=p;records=emptyList();loaded=false;fetch(false)}};if(loaded&&records.isEmpty())Text("조회된 기록이 없습니다.");records.forEach{r->Card{Column{listOf("video_version_id","quiz_version_id","scenario_version_id","session_id","position_seconds","progress_percent","status","score","max_score","event_type","created_at","updated_at","explanation","question_id","selected_choice_id","correct_choice_id").forEach{k->if(r.str(k).isNotBlank())Text("${historyLabel(k)}: ${r.str(k)}")};r.rows("feedback").forEach{f->if(f.str("explanation").isNotBlank())Text("해설: ${f.str("explanation")}")}}}};if(cursor.isNotBlank())LinkBtn("더 보기",!a.busy){fetch(true)}};ActionStatus(a)}
}
private fun historyLabel(k:String)=mapOf("video_version_id" to "영상 버전","quiz_version_id" to "퀴즈 버전","scenario_version_id" to "훈련 버전","session_id" to "훈련 세션","position_seconds" to "재생 위치(초)","progress_percent" to "진도(%)","status" to "상태","score" to "점수","max_score" to "최대 점수","event_type" to "학습 이벤트","explanation" to "해설","question_id" to "문항 ID","selected_choice_id" to "선택 ID","correct_choice_id" to "정답 ID","created_at" to "생성 시각","updated_at" to "갱신 시각")[k]?:k
