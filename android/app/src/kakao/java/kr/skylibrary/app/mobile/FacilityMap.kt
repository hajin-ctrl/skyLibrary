package kr.skylibrary.app.mobile
import androidx.compose.runtime.*
import androidx.compose.material3.Text
import androidx.compose.foundation.layout.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.kakao.vectormap.KakaoMapSdk
import com.kakao.vectormap.KakaoMap
import com.kakao.vectormap.MapView
import com.kakao.vectormap.LatLng
import com.kakao.vectormap.MapLifeCycleCallback
import com.kakao.vectormap.KakaoMapReadyCallback
import com.kakao.vectormap.label.LabelOptions
import kr.skylibrary.app.BuildConfig
import org.json.JSONObject

/** Optional real SDK, only built when provider use has been reviewed and native app key supplied.
 * Uses public facility coordinates, never device coordinates. No map request until the user opens it.
 */
@Composable fun FacilityMap(coord:JSONObject){
    val c=LocalContext.current;val owner=LocalLifecycleOwner.current
    val lat=coord.optDouble("latitude");val lon=coord.optDouble("longitude")
    if(!lat.isFinite()||!lon.isFinite()||lat !in -90.0..90.0||lon !in -180.0..180.0){Text("시설 위치를 확인할 수 없습니다.");return}
    var status by remember(lat,lon){mutableStateOf("지도 연결 중")};val view=remember(lat,lon){runCatching{KakaoMapSdk.init(c.applicationContext,BuildConfig.KAKAO_NATIVE_KEY);MapView(c)}.getOrNull()}
    if(view==null){Text("지도 SDK 초기화 실패 · 주소 또는 외부 지도를 이용하세요.");return}
    DisposableEffect(view,owner){
        val pos=LatLng.from(lat,lon)
        try{view.setFinishManually(true);view.start(object:MapLifeCycleCallback(){
            override fun onMapDestroy(){status="지도 종료"}
            override fun onMapError(error:Exception){status="지도 조회 불가 · 주소 또는 외부 지도 이용"}
        },object:KakaoMapReadyCallback(){
            override fun getPosition():LatLng=pos
            override fun getZoomLevel():Int=16
            override fun onMapReady(kakaoMap:KakaoMap){try{kakaoMap.labelManager?.layer?.addLabel(LabelOptions.from(pos).setStyles(android.R.drawable.ic_dialog_map));status="공식 시설 위치 · 현장 상태는 다를 수 있음"}catch(_:Exception){status="시설 표시 실패"}}
        })}catch(_:Exception){status="지도 실행 실패"}
        val observer=LifecycleEventObserver{_,event->try{when(event){Lifecycle.Event.ON_RESUME->view.resume();Lifecycle.Event.ON_PAUSE->view.pause();else->Unit}}catch(_:Exception){status="지도 조회 불가"}}
        owner.lifecycle.addObserver(observer)
        onDispose{owner.lifecycle.removeObserver(observer);runCatching{view.finish()}}
    }
    Text(status);AndroidView(factory={view},modifier=Modifier.fillMaxWidth().height(260.dp))
}
