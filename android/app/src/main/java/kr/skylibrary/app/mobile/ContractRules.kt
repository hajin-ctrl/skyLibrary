package kr.skylibrary.app.mobile
import java.time.Instant
import java.time.Duration
import java.util.UUID

fun pathMatches(template:String,path:String):Boolean {
    if(!path.matches(Regex("[A-Za-z0-9_/-]{1,200}"))||path.startsWith('/')||path.contains("//"))return false
    val a=template.split('/');val b=path.split('/')
    return a.size==b.size&&a.zip(b).all{(x,y)->if(x=="{id}")runCatching{UUID.fromString(y).toString().equals(y,true)}.getOrDefault(false)else x==y}
}
fun adminRouteAllowed(access:String,roles:List<String>):Boolean {
    val e="CONTENT_EDITOR" in roles;val r="CONTENT_REVIEWER" in roles;val s="SUPER_ADMIN" in roles;val a="ADMIN" in roles||s
    return when(access){"E"->e;"R"->r;"ER"->e||r||a;"RA"->r||a;"A"->a;"S"->s;else->false}
}
fun checkedFreshness(status:String,fetchedAt:String,expiresAt:String,now:Instant,maxAgeSeconds:Long):String=runCatching{
    val fetched=Instant.parse(fetchedAt);val expiry=Instant.parse(expiresAt);val age=Duration.between(fetched,now).seconds
    if(now.isBefore(fetched)||age>=maxAgeSeconds||expiry.isBefore(fetched)||maxAgeSeconds<=0)"unavailable" else when(status){"fresh"->if(now.isBefore(expiry))"fresh" else "stale";"stale"->"stale";else->"unavailable"}
}.getOrDefault("unavailable")

fun checkpointValid(version:String,position:Double,revision:Int):Boolean =
    runCatching{UUID.fromString(version).toString().equals(version,true)}.getOrDefault(false) &&
        position.isFinite() && position in 0.0..86400.0 && revision>=0

/** Facility coordinate only; user origin is not stored or transmitted by SkyLibrary. */
fun walkingDirectionsUrl(latitude:Double,longitude:Double):String? =
    if(latitude.isFinite() && longitude.isFinite() && latitude in -90.0..90.0 && longitude in -180.0..180.0)
        "https://www.google.com/maps/dir/?api=1&destination=$latitude%2C$longitude&travelmode=walking" else null

/** No arbitrary browser URL, query, credentials, redirects or URL-derived HTML. */
fun approvedEmbedUrl(value:String):String?=runCatching{
    val uri=java.net.URI(value)
    require(uri.scheme=="https" && uri.host in setOf("www.youtube.com","www.youtube-nocookie.com") && uri.rawUserInfo==null && uri.port==-1 && uri.rawQuery==null && uri.rawFragment==null)
    require(uri.rawPath.matches(Regex("/embed/[A-Za-z0-9_-]{11}")))
    value
}.getOrNull()
