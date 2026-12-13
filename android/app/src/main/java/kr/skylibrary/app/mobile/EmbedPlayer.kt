package kr.skylibrary.app.mobile

import android.annotation.SuppressLint
import android.webkit.WebView
import android.webkit.WebViewClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceError
import android.webkit.WebResourceResponse
import android.webkit.CookieManager
import android.webkit.SslErrorHandler
import android.net.http.SslError
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner

/** Opt-in development only. No JavaScript bridge, file access, auth headers or progress credit. */
@SuppressLint("SetJavaScriptEnabled")
@Composable fun ApprovedEmbedPlayer(url:String,onClose:()->Unit){
    val context=LocalContext.current;val lifecycle=LocalLifecycleOwner.current
    val close by rememberUpdatedState(onClose)
    val view=remember(url){WebView(context).apply{
        settings.javaScriptEnabled=true
        settings.domStorageEnabled=true
        settings.allowFileAccess=false;settings.allowContentAccess=false
        settings.javaScriptCanOpenWindowsAutomatically=false;settings.setSupportMultipleWindows(false)
        settings.mediaPlaybackRequiresUserGesture=true
        settings.mixedContentMode=android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW
        settings.safeBrowsingEnabled=true
        CookieManager.getInstance().setAcceptThirdPartyCookies(this,false)
        webViewClient=object:WebViewClient(){
            override fun shouldOverrideUrlLoading(v:WebView,r:WebResourceRequest):Boolean = r.isForMainFrame && r.url.toString()!=url
            override fun onReceivedSslError(v:WebView,handler:SslErrorHandler,error:SslError){handler.cancel();close()}
            override fun onReceivedError(v:WebView,r:WebResourceRequest,error:WebResourceError){if(r.isForMainFrame)close()}
            override fun onReceivedHttpError(v:WebView,r:WebResourceRequest,response:WebResourceResponse){if(r.isForMainFrame)close()}
        }
        require(approvedEmbedUrl(url)!=null)
        loadUrl(url,mapOf("Referer" to "https://${context.packageName}/"))
    }}
    DisposableEffect(view,lifecycle){
        val observer=LifecycleEventObserver{_,event->if(event==Lifecycle.Event.ON_STOP){view.onPause();close()}}
        lifecycle.lifecycle.addObserver(observer)
        onDispose{lifecycle.lifecycle.removeObserver(observer);view.stopLoading();view.onPause();view.destroy()}
    }
    AndroidView(factory={view},modifier=Modifier.fillMaxWidth().height(280.dp))
}
