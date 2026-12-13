import kr.skylibrary.app.mobile.checkpointValid
fun main(){
    val id="00000000-0000-4000-8000-000000000001"
    check(checkpointValid(id,0.0,0));check(checkpointValid(id,86400.0,2));check(!checkpointValid(id,-1.0,1));check(!checkpointValid(id,86400.1,1));check(!checkpointValid(id,Double.NaN,1));check(!checkpointValid(id,Double.POSITIVE_INFINITY,1));check(!checkpointValid(id,1.0,-1));check(!checkpointValid("not-id",1.0,1));println("8 checkpoint checks PASS (JVM only)")
}
