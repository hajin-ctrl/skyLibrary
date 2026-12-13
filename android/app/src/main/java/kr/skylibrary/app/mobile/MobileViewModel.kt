package kr.skylibrary.app.mobile

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import org.json.JSONObject

class MobileViewModel(app:Application):AndroidViewModel(app){
    val api by lazy { ApiClient.instance(app) }
    private val _user=MutableStateFlow<JSONObject?>(null);val user=_user.asStateFlow()
    private val _health=MutableStateFlow("연결 확인 전");val health=_health.asStateFlow()
    private val _config=MutableStateFlow<JSONObject?>(null);val config=_config.asStateFlow()
    private val _region=MutableStateFlow<Pair<String,String>?>(null);val region=_region.asStateFlow()
    private val _deletion=MutableStateFlow<Pair<String,String>?>(null);val deletion=_deletion.asStateFlow()
    fun rememberDeletion(receipt:String,status:String){if(receipt.isNotBlank())_deletion.value=receipt to status}
    suspend fun refreshDeletion(){val d=_deletion.value?:return;_deletion.value=d.first to api.request("POST","users/deletion-status",payload=obj("receipt_token" to d.first)).str("status")}
    private val _grade=MutableStateFlow("E12");val grade=_grade.asStateFlow()
    init{viewModelScope.launch{try{if(api.hasSession())loadUser()}catch(e:CancellationException){throw e}catch(_:Exception){_user.value=null}};check()}
    fun check(){viewModelScope.launch{try{api.request("GET","health");_health.value="서버 생존 확인 (서비스 준비 완료 아님)";_config.value=api.request("GET","app/config")}catch(e:CancellationException){throw e}catch(_:Exception){_health.value="서버 상태 확인 불가";_config.value=null}}}
    fun chooseRegion(code:String,label:String){_region.value=code to label}
    fun chooseGrade(code:String){if(code in GRADES.keys)_grade.value=code}
    suspend fun loadUser(){_user.value=api.request("GET","users/me",auth=true)}
    suspend fun login(tokens:JSONObject){ProgressQueue.purge(getApplication());_deletion.value=null;api.setSession(tokens);try{loadUser()}catch(e:Exception){api.clear();_user.value=null;throw e}}
    suspend fun logout(){try{api.logout()}finally{_user.value=null;ProgressQueue.purge(getApplication())}}
    suspend fun clear(){api.clear();_user.value=null;ProgressQueue.purge(getApplication())}
    suspend fun syncIdentity(){if(!api.hasSession())_user.value=null}
}
val GRADES=linkedMapOf("E12" to "초등 1~2학년","E34" to "초등 3~4학년","E56" to "초등 5~6학년","M" to "중학생","H" to "고등학생")
