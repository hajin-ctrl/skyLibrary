package kr.skylibrary.app.mobile

import android.os.SystemClock
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.common.Player
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.PlayerView
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import org.json.JSONObject
import kr.skylibrary.app.BuildConfig

/** Direct MP4/HLS only; official embedded/external links are opened in the browser without tracking. */
@androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)
@Composable fun VideoScreen(vm:MobileViewModel,video:JSONObject,back:()->Unit,goAccount:()->Unit){
    val context=LocalContext.current;val lifecycle=LocalLifecycleOwner.current;val a=action(vm);val api=vm.api;val user by vm.user.collectAsStateWithLifecycle()
    var play by remember{mutableStateOf<JSONObject?>(null)};var pos by remember{mutableLongStateOf(0)};var revision by remember{mutableIntStateOf(0)};var progress by remember{mutableStateOf<JSONObject?>(null)};var notice by remember{mutableStateOf("")};var trackingFailed by remember{mutableStateOf(false)}
    var embed by remember{mutableStateOf<String?>(null)};var embedConsent by remember{mutableStateOf(false)}
    val canEmbed=BuildConfig.DEBUG&&BuildConfig.EMBED_TEST_APPROVED&&user?.str("email")?.endsWith("@example.invalid",ignoreCase=true)==true&&video.str("playback_type")=="embed"&&approvedEmbedUrl(video.str("playback_url"))!=null
    val version=video.str("version_id");val track=video.optBoolean("tracking_supported")&&user!=null&&video.str("playback_type") in setOf("mp4","hls")
    suspend fun confirmed():JSONObject{val v=api.request("GET","education/videos/${uuid(video.str("content_id"))}");require(v.str("version_id")==version && v.str("publication_state")=="published" && v.str("playback_url")==video.str("playback_url"));return v}
    suspend fun readProgress():JSONObject?{var cursor="";repeat(50){val q=mutableMapOf("limit" to "100");if(cursor.isNotBlank())q["cursor"]=cursor;val r=api.request("GET","education/progress",q,auth=true);r.rows().firstOrNull{it.str("video_version_id")==version}?.let{return it};cursor=r.str("next_cursor");if(cursor.isBlank())return null};error("progress page limit")}
    fun start(){a.run{val v=confirmed();if(v.str("playback_type") in setOf("embed","external")){if(!openHttps(context,v.str("playback_url")))error("external link");return@run};require(v.str("playback_type") in setOf("mp4","hls"));require(v.str("playback_url").startsWith("https://"));if(track){val p=readProgress();revision=p?.optInt("revision")?:0;pos=p?.optDouble("position_seconds",0.0)?.toLong()?:0;progress=p};notice="";trackingFailed=false;play=v}}
    LaunchedEffect(embed,user?.str("id")){if(embed==null)return@LaunchedEffect;if(!canEmbed){embed=null;return@LaunchedEffect};try{while(true){delay(15000);confirmed()}}catch(e:CancellationException){throw e}catch(_:Exception){embed=null;notice="공개 상태 재확인 실패 · 임베드 종료"}}
    val player=remember(play){play?.let{v->ExoPlayer.Builder(context).build().apply{val item=MediaItem.Builder().setUri(v.str("playback_url"));if(v.str("playback_type")=="hls")item.setMimeType(MimeTypes.APPLICATION_M3U8);setMediaItem(item.build());seekTo(pos*1000);prepare();playWhenReady=false}}}
    DisposableEffect(player,lifecycle){val observer=LifecycleEventObserver{_,e->if(e==Lifecycle.Event.ON_STOP)player?.pause()};lifecycle.lifecycle.addObserver(observer);onDispose{lifecycle.lifecycle.removeObserver(observer);player?.release()}}
    // A single coroutine owns revision writes. A seek or lost connection never credits the gap.
    LaunchedEffect(player,track){val p=player?:return@LaunchedEffect;var previous=p.currentPosition;var delta=0.0;var lastSend=SystemClock.elapsedRealtime();var lastCheck=lastSend;var lastPlaying=false;var ended=false;var jumped=false
        val listener=object:Player.Listener{override fun onPositionDiscontinuity(oldPosition:Player.PositionInfo,newPosition:Player.PositionInfo,reason:Int){if(reason==Player.DISCONTINUITY_REASON_SEEK || reason==Player.DISCONTINUITY_REASON_SEEK_ADJUSTMENT)jumped=true}};p.addListener(listener)
        suspend fun save(event:String,seconds:Double,credit:Double){if(!track)return;val duration=video.optDouble("duration_seconds",86400.0);val result=api.request("POST","education/progress",payload=obj("video_version_id" to uuid(version),"position_seconds" to seconds.coerceIn(0.0,duration.coerceAtMost(86400.0)),"watched_delta_seconds" to credit.coerceIn(0.0,120.0),"revision" to revision,"event_type" to event),auth=true,idempotency=idem());revision=result.getInt("revision");progress=result;lastSend=SystemClock.elapsedRealtime()}
        try{if(track)save("seek",p.currentPosition/1000.0,0.0)
            while(true){delay(1000);val now=SystemClock.elapsedRealtime();val position=p.currentPosition;val diff=(position-previous)/1000.0
                if(now-lastCheck>=15000){confirmed();lastCheck=now}
                if(p.playerError!=null)error("player failed")
                if(jumped || diff<0 || diff>2.5){jumped=false;delta=0.0;save("seek",position/1000.0,0.0)}else if(lastPlaying&&diff>0)delta+=diff
                val event=when{p.playbackState==Player.STATE_ENDED&&!ended->"end";lastPlaying&&!p.isPlaying->"pause";p.isPlaying&&now-lastSend>=10000->"heartbeat";else->null}
                if(event!=null){save(event,position/1000.0,delta);delta=0.0;if(event=="end")ended=true};if(p.playbackState!=Player.STATE_ENDED)ended=false
                previous=position;lastPlaying=p.isPlaying
            }
        }catch(e:CancellationException){throw e}catch(e:Exception){p.pause();trackingFailed=true;notice="재생 또는 공개 상태/진도 확인 실패. 영상과 서버 기록을 다시 조회하세요.";if(e is java.io.IOException && track){val owner=user; if(owner!=null){val queued=try{ProgressQueue.enqueue(context,owner,version,p.currentPosition/1000.0,revision)}catch(cancel:CancellationException){throw cancel}catch(_:Exception){false};if(queued)notice="시험 계정의 마지막 위치만 암호화해 재전송 대기 중입니다. 시청 인정·완료는 저장하지 않습니다."}};play=null}finally{p.removeListener(listener)}
    }
    Panel{LinkBtn("목록으로",true,back);Title(video.str("title"));SourceRows(video);Text("재생 방식: ${video.str("playback_type")}")
        if(!track)Text("진도 추적 미지원 또는 비회원입니다. 링크 클릭만으로 완료되지 않습니다.")
        if(user==null)LinkBtn("학습 기록용 로그인",true,goAccount)
        Btn(if(trackingFailed)"서버 기록 다시 조회 후 재생" else if(video.str("playback_type") in setOf("external","embed"))"공식 외부 영상 열기" else "영상 확인 및 이어보기",!a.busy&&player==null&&embed==null){start()}
        if(canEmbed&&embed==null)LinkBtn("검수된 인앱 임베드 시험",!a.busy){embedConsent=true}
        if(embedConsent)AlertDialog(onDismissRequest={embedConsent=false},title={Text("외부 영상 제공자 연결")},text={Text("성인 운영자 전용 시험입니다. YouTube에 연결하며 기기·앱 정보가 제공될 수 있습니다. 학습 진도는 인정하지 않습니다.")},confirmButton={TextButton(onClick={embedConsent=false;a.run{val v=confirmed();require(canEmbed);embed=approvedEmbedUrl(v.str("playback_url"))?:error("embed denied")}}){Text("동의하고 열기")}},dismissButton={TextButton(onClick={embedConsent=false}){Text("취소")}})
        embed?.let{url->ApprovedEmbedPlayer(url){embed=null};LinkBtn("임베드 닫기"){embed=null}}
        if(player!=null){AndroidView(factory={PlayerView(it).apply{this.player=player}},update={it.player=player},modifier=Modifier.fillMaxWidth().height(240.dp));LinkBtn("재생 종료",true){player.pause();play=null}}
        progress?.let{Text("서버 진도: ${it.str("progress_percent")}% · ${it.str("status")}");Text("기록 위치: ${it.str("position_seconds")}초")};if(notice.isNotBlank())Text(notice,color=MaterialTheme.colorScheme.error)
        Text("재생 기록은 서버가 인정한 구간 기준이며 실제 시청을 증명하지 않습니다. 종료 직전 기록은 네트워크 상태에 따라 저장되지 않을 수 있습니다.",style=MaterialTheme.typography.bodySmall)
        ReportButtons(vm,version);ActionStatus(a)
    }
}
