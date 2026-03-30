package tools.coverage.defuse;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.objectweb.asm.ClassReader;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.analysis.BasicValue;
import org.objectweb.asm.tree.analysis.BasicInterpreter;

import br.usp.each.saeg.asm.defuse.FlowAnalyzer;

/**
 * Runs ASM-DefUse {@link FlowAnalyzer} on the first concrete method of a {@code .class} file.
 */
public final class DefUseDemo {

    public static void main(String[] args) throws IOException {
        if (args.length < 1) {
            System.err.println("Usage: DefUseDemo <path-to.class>");
            System.exit(1);
        }
        Path p = Path.of(args[0]);
        if (!Files.isRegularFile(p)) {
            System.err.println("Not a file: " + p.toAbsolutePath());
            System.exit(2);
        }
        byte[] bytes = Files.readAllBytes(p);
        ClassReader cr = new ClassReader(bytes);
        ClassNode cn = new ClassNode();
        cr.accept(cn, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);

        MethodNode target = null;
        for (Object o : cn.methods) {
            MethodNode mn = (MethodNode) o;
            if (!"<init>".equals(mn.name) && !"<clinit>".equals(mn.name)) {
                target = mn;
                break;
            }
        }
        if (target == null) {
            System.err.println("No suitable method found.");
            System.exit(3);
        }

        String internalName = cn.name;
        FlowAnalyzer<BasicValue> analyzer = new FlowAnalyzer<>(new BasicInterpreter());
        try {
            analyzer.analyze(internalName, target);
        } catch (Exception e) {
            System.err.println("Analysis failed: " + e.getMessage());
            System.exit(4);
        }

        int[][] blocks = analyzer.getBasicBlocks();
        int[][] succ = analyzer.getSuccessors();
        System.out.println("Class:  " + internalName.replace('/', '.'));
        System.out.println("Method: " + target.name + target.desc);
        System.out.println("Instructions: " + target.instructions.size());
        System.out.println("Basic blocks: " + (blocks == null ? 0 : blocks.length));
        if (succ != null && target.instructions.size() > 0) {
            System.out.println("Example: instruction 0 has " + succ[0].length + " successor(s)");
        }
    }
}
