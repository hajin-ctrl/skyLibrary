package kr.skylibrary.app.emergency

import java.util.Base64
fun main(args:Array<String>){
    val pin=args[0];val payload=Base64.getDecoder().decode(args[1]);val m=Manifest(args[2],args[3].toLong(),1,13,args[4],"fixture",args[5],args[6].toLong(),args[7].toLong())
    var count=0
    fun checkTest(test:()->Unit){test();count++}
    fun reject(test:()->Unit){checkTest{check(runCatching(test).isFailure)}}
    checkTest{BundleCrypto.verify(m,payload,pin,"fixture",13,m.issued,2)}
    reject{BundleCrypto.verify(m,payload+byteArrayOf(0),pin,"fixture",13,m.issued,2)}
    reject{BundleCrypto.verify(m.copy(no=3),payload,pin,"fixture",13,m.issued,2)}
    reject{BundleCrypto.verify(m,payload,pin,"fixture",13,m.expires,2)}
    reject{BundleCrypto.verify(m,payload,pin,"fixture",13,m.issued,3)}
    reject{BundleCrypto.verify(m,payload,"","fixture",13,m.issued,2)}
    reject{BundleCrypto.verify(m,payload,pin,"wrong",13,m.issued,2)}
    reject{BundleCrypto.verify(m,payload,pin,"fixture",12,m.issued,2)}
    checkTest{check(trustedTime(106,7000,3,100,1000,3)==106L)}
    checkTest{check(trustedTime(101,7000,3,100,1000,3)==null)}
    checkTest{check(trustedTime(106,7000,4,100,1000,3)==null)}
    checkTest{check(trustedTime(99,7000,3,100,1000,3)==null)}
    val steps=mapOf("start" to Step("synthetic start",false),"next" to Step("synthetic next",false),"end" to Step("synthetic end",true))
    val q1=Question("q1","start","f1","synthetic",1,listOf(Choice("y","yes","yes","next"),Choice("u","unknown","unknown","end")))
    val q2=Question("q2","next","f2","synthetic",1,listOf(Choice("y","yes","yes","end"),Choice("u","unknown","unknown","end")))
    val p=Protocol("fixture","fixture","fixture","start",2,steps,listOf(q1,q2),listOf("fixture"));val s=p.start()
    checkTest{check(p.view(s).second?.id=="q1")}
    val n=p.answer(s,0,"q1","y")
    checkTest{check(p.view(n).second?.id=="q2" && n.facts["f1"]=="yes")}
    reject{p.answer(n,0,"q1","y")}
    reject{p.answer(n,1,"q2","not-a-choice")}
    checkTest{check(p.view(p.answer(s,0,"q1","u")).second==null)}
    checkTest{check(p.view(p.answer(n,1,"q2","y")).second==null)}
    checkTest{check(p.start().facts.isEmpty())}
    checkTest{check(p.view(s.copy(facts=mapOf("f1" to "yes"))).second?.id=="q2")}
    println("$count JVM checks passed (real ECDSA verification of Python signature; synthetic protocol)")
}
