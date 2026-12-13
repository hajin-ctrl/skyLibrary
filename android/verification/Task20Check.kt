import kr.skylibrary.app.mobile.approvedEmbedUrl
import kr.skylibrary.app.mobile.walkingDirectionsUrl
fun main(){
    val valid="https://www.youtube.com/embed/abcdefghijk"
    check(approvedEmbedUrl(valid)==valid)
    check(approvedEmbedUrl("https://www.youtube-nocookie.com/embed/abcdefghijk")!=null)
    check(approvedEmbedUrl("$valid?autoplay=1")==null)
    check(approvedEmbedUrl("$valid#fragment")==null)
    check(approvedEmbedUrl("https://www.youtube.com.evil.invalid/embed/abcdefghijk")==null)
    check(approvedEmbedUrl("https://www.youtube.com@evil.invalid/embed/abcdefghijk")==null)
    check(approvedEmbedUrl("https://www.youtube.com:443/embed/abcdefghijk")==null)
    check(approvedEmbedUrl("http://www.youtube.com/embed/abcdefghijk")==null)
    val route=walkingDirectionsUrl(37.0,127.0)!!
    check(route=="https://www.google.com/maps/dir/?api=1&destination=37.0%2C127.0&travelmode=walking")
    check(walkingDirectionsUrl(Double.NaN,127.0)==null)
    check(walkingDirectionsUrl(91.0,127.0)==null)
    check(walkingDirectionsUrl(37.0,181.0)==null)
    println("12 embed/directions checks PASS (JVM only)")
}
