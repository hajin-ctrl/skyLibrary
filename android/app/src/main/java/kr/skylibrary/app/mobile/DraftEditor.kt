package kr.skylibrary.app.mobile

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import org.json.JSONArray
import org.json.JSONObject

/** Contract-derived typed form for each draft type; server remains authoritative.
 * No values that purport to be official evidence are prefilled. */
private fun schemaFor(root:JSONObject,raw:JSONObject):JSONObject {
    val ref=raw.str("\$ref")
    if(ref.isNotBlank())return root.getJSONObject(ref.substringAfterLast('/'))
    val alternatives=raw.optJSONArray("anyOf")
    if(alternatives!=null)for(i in 0 until alternatives.length()){val option=alternatives.getJSONObject(i);if(option.str("type")!="null")return schemaFor(root,option)}
    return raw
}
private fun blank(root:JSONObject,raw:JSONObject):Any?=when(schemaFor(root,raw).str("type")){
    "object"->JSONObject();"array"->JSONArray();else->JSONObject.NULL
}
private val labels=mapOf("title" to "제목","sources" to "공식 출처","grade_codes" to "학년군","category_ids" to "분류 UUID","expected_version_id" to "현재 버전 UUID","playback_type" to "재생 방식","playback_url" to "공식 영상 주소","duration_seconds" to "영상 길이(초)","agency" to "기관","source_url" to "공식 원문 URL","published_on" to "원문 게시일","license_note" to "이용권 증빙","locator" to "페이지·절 위치","questions" to "문항","choices" to "선택지","prompt" to "질문","explanation" to "해설","is_correct" to "정답 여부","points" to "배점","steps" to "훈련·대응 단계","publish_date" to "발행일","slot" to "카드 슬롯","body" to "본문","upload_token" to "검역 업로드 토큰","approved_text" to "검수 문구","prohibitions" to "금지 행동","required_facts" to "확인할 사실")
private fun label(key:String)=labels[key]?:key
private fun JSONObject.copyObject()=JSONObject(toString())
private fun JSONArray.copyWith(index:Int,item:Any?):JSONArray=JSONArray().also{out->for(i in 0 until length())out.put(if(i==index)item?:JSONObject.NULL else opt(i))}
private fun JSONArray.without(index:Int):JSONArray=JSONArray().also{out->for(i in 0 until length())if(i!=index)out.put(opt(i))}

@Composable fun StructuredDraftEditor(schemas:JSONObject,name:String,value:JSONObject,onChange:(JSONObject)->Unit){
    val schema=schemas.optJSONObject(name)?:return
    Text("${label(name)} · 구조화 편집",style=MaterialTheme.typography.titleMedium)
    DraftValue(schemas,schema,name,value,{next->if(next is JSONObject)onChange(next)},true,0)
}
@Composable private fun DraftValue(root:JSONObject,raw:JSONObject,name:String,value:Any?,change:(Any?)->Unit,required:Boolean,depth:Int){
    if(depth>12){Text("중첩 한도 초과");return}
    val schema=schemaFor(root,raw);val enum=schema.optJSONArray("enum");val title=label(name)+(if(required)" *" else "")
    val nullable=raw.optJSONArray("anyOf")?.let{a->(0 until a.length()).any{a.getJSONObject(it).str("type")=="null"}}==true
    if(nullable)LinkBtn("$title · 값 없음(null)"){change(JSONObject.NULL)}
    if(enum!=null){Text(title);for(i in 0 until enum.length()){val option=enum.getString(i);LinkBtn((if(value==option)"✓ " else "")+option){change(option)}};return}
    when(schema.str("type")){
        "object"->{val o=value as? JSONObject?:JSONObject();val props=schema.optJSONObject("properties")?:return;val requiredNames=schema.optJSONArray("required")?.let{a->(0 until a.length()).map{a.getString(it)}.toSet()}?:emptySet();val names=props.keys().asSequence().toList()
            for(k in names){key(k){val child=props.getJSONObject(k);DraftValue(root,child,k,o.opt(k),{x->change(o.copyObject().apply{put(k,x?:JSONObject.NULL)})},k in requiredNames,depth+1)}}}
        "array"->{val a=value as? JSONArray?:JSONArray();val item=schema.getJSONObject("items");val max=schema.optInt("maxItems",100).coerceAtMost(100);val min=schema.optInt("minItems",0);Text("$title · ${a.length()}개 (최소 $min / 최대 $max)")
            if(value !is JSONArray)LinkBtn("빈 목록 설정"){change(JSONArray())}
            for(i in 0 until a.length().coerceAtMost(max)){key(i){Card(Modifier.fillMaxWidth()){Column(Modifier.padding(8.dp)){Text("${label(name)} ${i+1}");DraftValue(root,item,"$name #${i+1}",a.opt(i),{v->change(a.copyWith(i,v))},true,depth+1);LinkBtn("이 항목 제거"){change(a.without(i))}}}}}
            LinkBtn("${label(name)} 항목 추가",a.length()<max){change(JSONArray(a.toString()).put(blank(root,item)))}}
        "boolean"->{Text(title);Row{RadioButton(selected=value==true,onClick={change(true)});Text("예");RadioButton(selected=value==false,onClick={change(false)});Text("아니오")}}
        else->{val str=if(value==null||value==JSONObject.NULL)"" else value.toString();val type=schema.str("type")
            Field(title,str,{v->val next:Any?=if(v.isEmpty()&&!required)JSONObject.NULL else when(type){"integer"->v.toIntOrNull()?:v;"number"->v.toDoubleOrNull()?.takeIf{it.isFinite()}?:v;else->v};change(next)},secret=name.contains("token"),multi=schema.optInt("maxLength",0)>1000 && !name.contains("token"))}
    }
}
