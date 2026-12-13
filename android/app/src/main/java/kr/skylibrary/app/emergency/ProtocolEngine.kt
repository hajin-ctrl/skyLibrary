package kr.skylibrary.app.emergency

data class Choice(val id:String,val code:String,val label:String,val to:String)
data class Question(val id:String,val step:String,val fact:String,val text:String,val priority:Int,val choices:List<Choice>)
data class Step(val text:String,val terminal:Boolean)
data class Protocol(val id:String,val version:String,val title:String,val entry:String,val max:Int,val steps:Map<String,Step>,val questions:List<Question>,val sources:List<String>) {
    fun start()=Session(entry,emptyMap(),emptySet(),0,0)
    fun view(s:Session):Pair<Session,Question?> {
        var x=s
        repeat(steps.size+1) {
            val step=steps.getValue(x.step);if(step.terminal)return x to null
            val qs=questions.filter{it.step==x.step}.sortedWith(compareByDescending<Question>{it.priority}.thenBy{it.id})
            val known=qs.firstOrNull{x.facts[it.fact]!=null && x.facts[it.fact]!="unknown"}
            if(known!=null){x=x.copy(step=known.choices.single{it.code==x.facts[known.fact]}.to);return@repeat}
            require(x.count<max)
            val q=qs.firstOrNull{it.id !in x.asked && it.fact !in x.facts}?:error("no approved question")
            return x to q
        };error("cycle")
    }
    fun answer(s:Session, revision:Int, question:String, choice:String):Session {
        require(s.revision==revision);val (x,q)=view(s);require(q!=null && q.id==question)
        val c=q.choices.single{it.id==choice};return x.copy(step=c.to,facts=x.facts+(q.fact to c.code),asked=x.asked+q.id,count=x.count+1,revision=x.revision+1)
    }
}
data class Session(val step:String,val facts:Map<String,String>,val asked:Set<String>,val count:Int,val revision:Int)
