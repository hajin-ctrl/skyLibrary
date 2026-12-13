package kr.skylibrary.app.emergency
import org.json.JSONObject
import java.util.UUID

/** No user text or inference is persisted. Only explicit signed choices lead to approved steps. */
private fun JSONObject.keysList()=keys().asSequence().toList()
fun parseProtocols(payload:ByteArray):List<Protocol>{
    val root=JSONObject(payload.toString(Charsets.UTF_8));require(root.getInt("schema_version")==1)
    val arr=root.getJSONArray("protocols");require(arr.length() in 1..20)
    val protocols=(0 until arr.length()).map{ i ->
        val p=arr.getJSONObject(i);val steps=p.getJSONObject("steps");val questions=p.getJSONObject("questions");val options=p.getJSONObject("options");val branches=p.getJSONArray("branches");val src=p.getJSONArray("sources")
        require(steps.length() in 1..100 && questions.length()<=200 && branches.length()<=2400 && src.length() in 1..20)
        val bs=mutableMapOf<Pair<String,String>,String>();for(j in 0 until branches.length()){val b=branches.getJSONArray(j);require(b.length()==3 && bs.put(b.getString(0) to b.getString(1),b.getString(2))==null)}
        val forbidden=p.getJSONObject("prohibitions");require(forbidden.keysList().all{steps.has(it)})
        val sm=steps.keysList().associateWith{ key->UUID.fromString(key);val st=steps.getJSONObject(key);val main=st.getString("text").also{require(it.length in 1..8000)};val f=forbidden.optJSONArray(key);val notes=if(f==null) emptyList() else (0 until f.length()).map{f.getString(it).also{t->require(t.length in 1..1000)}};Step(main+(if(notes.isEmpty()) "" else "\n\n금지 행동\n"+notes.joinToString("\n")),st.getBoolean("terminal"))}
        val qs=questions.keysList().map{key->UUID.fromString(key);val q=questions.getJSONObject(key);val opts=options.getJSONObject(key);require(opts.length() in 2..12)
            val cs=opts.keysList().sorted().map{oid->UUID.fromString(oid);val o=opts.getJSONObject(oid);Choice(oid,o.getString("code"),o.getString("label").also{require(it.length in 1..500)},bs.getValue(key to oid).also{require(it in sm)})}
            require(cs.count{it.code=="unknown"}==1 && cs.map{it.code}.distinct().size==cs.size)
            Question(key,q.getString("step").also{require(it in sm)},q.getString("fact").also{require(it.isNotBlank())},q.getString("text").also{require(it.length in 1..500)},q.getInt("priority"),cs)
        }
        require(sm.all{(id,st)->st.terminal==qs.none{it.step==id}} && bs.size==qs.sumOf{it.choices.size})
        val sources=(0 until src.length()).map{j->val s=src.getJSONObject(j);val url=s.getString("source_url");require(url.startsWith("https://"));s.getString("agency")+" · "+s.getString("title")+"\n"+url+"\n"+s.optString("locator","")}
        Protocol(p.getString("scenario_id").also{UUID.fromString(it)},p.getString("version_id").also{UUID.fromString(it)},p.getString("title").also{require(it.isNotBlank())},p.getString("entry").also{require(it in sm)},p.getInt("max_questions").also{require(it in 0..2)},sm,qs,sources)
    };require(protocols.map{it.id}.distinct().size==protocols.size);return protocols
}
