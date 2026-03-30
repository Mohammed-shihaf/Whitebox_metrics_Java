package tools.coverage.pit;

import java.nio.file.Files;
import java.nio.file.Path;

import javax.xml.parsers.DocumentBuilderFactory;

import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

/**
 * Summarizes Pitest {@code mutations.xml} (killed / survived counts).
 */
public final class PitMutationsSummary {

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            System.err.println("Usage: PitMutationsSummary <path-to-mutations.xml>");
            System.exit(1);
        }
        Path xml = Path.of(args[0]);
        if (!Files.isRegularFile(xml)) {
            System.err.println("Not a file: " + xml.toAbsolutePath());
            System.exit(2);
        }
        Summary s = summarize(xml);
        System.out.println(xml.toAbsolutePath());
        System.out.println("total=" + s.total + " killed=" + s.killed + " survived=" + s.survived + " other=" + s.other);
        double score = s.total == 0 ? 0.0 : 100.0 * s.killed / s.total;
        System.out.printf("mutation_score=%.2f%%%n", score);
    }

    static Summary summarize(Path xml) throws Exception {
        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(false);
        Document doc = f.newDocumentBuilder().parse(xml.toFile());
        NodeList mutations = doc.getDocumentElement().getElementsByTagName("mutation");
        int killed = 0;
        int survived = 0;
        int other = 0;
        for (int i = 0; i < mutations.getLength(); i++) {
            Element m = (Element) mutations.item(i);
            String status = m.getAttribute("status");
            if (status == null || status.isEmpty()) {
                other++;
                continue;
            }
            switch (status.trim().toUpperCase()) {
                case "KILLED" -> killed++;
                case "SURVIVED" -> survived++;
                default -> other++;
            }
        }
        return new Summary(killed + survived + other, killed, survived, other);
    }

    record Summary(int total, int killed, int survived, int other) {}
}
