import kr.skylibrary.app.mobile.*
import java.time.Instant
fun main(){
    var count=0
    fun test(value:Boolean){check(value);count++}
    val p="education/videos/{id}";val good="00000000-0000-4000-8000-000000000001"
    test(pathMatches(p,"education/videos/$good"));test(!pathMatches(p,"education/videos/1-1-1-1-1"));test(!pathMatches(p,"https://example.invalid"));test(!pathMatches(p,"education/videos/../health"));test(!pathMatches(p,"education/videos/$good?x=1"));test(!pathMatches(p,"/education/videos/$good"));test(!pathMatches(p,"education/videos/$good/"));test(pathMatches("health","health"));test(!pathMatches("health","admin/health"))
    test(adminRouteAllowed("E",listOf("CONTENT_EDITOR")));test(!adminRouteAllowed("R",listOf("CONTENT_EDITOR")));test(!adminRouteAllowed("A",listOf("CONTENT_REVIEWER")));test(adminRouteAllowed("A",listOf("SUPER_ADMIN")));test(!adminRouteAllowed("E",listOf("SUPER_ADMIN")));test(adminRouteAllowed("ER",listOf("ADMIN")));test(adminRouteAllowed("RA",listOf("CONTENT_REVIEWER")));test(!adminRouteAllowed("S",listOf("USER")));test(!adminRouteAllowed("unknown",listOf("SUPER_ADMIN")))
    val f="2026-01-01T00:00:00Z";val e="2026-01-01T00:01:00Z";val now=Instant.parse("2026-01-01T00:00:59Z")
    test(checkedFreshness("fresh",f,e,now,180)=="fresh");test(checkedFreshness("fresh",f,e,Instant.parse(e),180)=="stale");test(checkedFreshness("stale",f,e,now,180)=="stale");test(checkedFreshness("fresh",f,e,Instant.parse(f).plusSeconds(180),180)=="unavailable");test(checkedFreshness("fresh",f,e,Instant.parse(f).minusMillis(1),180)=="unavailable");test(checkedFreshness("fresh",f,"",now,180)=="unavailable");test(checkedFreshness("unavailable",f,e,now,180)=="unavailable");test(checkedFreshness("bad",f,e,now,180)=="unavailable");test(checkedFreshness("fresh",e,f,now,180)=="unavailable")
    println("TASK-15 pure JVM checks: $count passed")
}
