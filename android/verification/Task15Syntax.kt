import com.intellij.openapi.util.Disposer
import com.intellij.psi.PsiErrorElement
import com.intellij.psi.util.PsiTreeUtil
import org.jetbrains.kotlin.cli.jvm.compiler.KotlinCoreEnvironment
import org.jetbrains.kotlin.cli.jvm.compiler.EnvironmentConfigFiles
import org.jetbrains.kotlin.config.CompilerConfiguration
import org.jetbrains.kotlin.psi.KtPsiFactory
import java.io.File
fun main(args:Array<String>){
 val disposable=Disposer.newDisposable();try{val env=KotlinCoreEnvironment.createForProduction(disposable,CompilerConfiguration(),EnvironmentConfigFiles.JVM_CONFIG_FILES);val factory=KtPsiFactory(env.project,false);var count=0
 for(arg in args){val f=File(arg);val kt=factory.createFile(f.name,f.readText());val errors=PsiTreeUtil.collectElementsOfType(kt,PsiErrorElement::class.java);for(e in errors){println("${f.name}:${f.readText().take(e.textOffset).count{it=='\n'}+1}: ${e.errorDescription}");count++}}
 println("Parsed ${args.size} Kotlin files; syntax errors=$count");check(count==0)
 }finally{Disposer.dispose(disposable)}
}
