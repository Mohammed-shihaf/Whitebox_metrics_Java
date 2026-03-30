package tools.coverage.jacoco;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;

import javax.xml.parsers.DocumentBuilderFactory;

import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

/**
 * Summarizes JaCoCo XML report ({@code jacoco.xml}) counters (LINE, BRANCH, etc.).
 */
public final class JacocoXmlSummary {

    private static final String NS = "http://www.jacoco.org/jacoco/report";

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            System.err.println("Usage: JacocoXmlSummary <path-to-jacoco.xml>");
            System.exit(1);
        }
        Path xml = Path.of(args[0]);
        if (!Files.isRegularFile(xml)) {
            System.err.println("Not a file: " + xml.toAbsolutePath());
            System.exit(2);
        }
        Map<String, Totals> agg = aggregate(xml);
        System.out.println(xml.toAbsolutePath());
        for (Map.Entry<String, Totals> e : agg.entrySet()) {
            Totals t = e.getValue();
            double pct = t.total() == 0 ? 0.0 : 100.0 * t.covered / t.total();
            System.out.printf("%s missed=%d covered=%d coverage=%.2f%%%n", e.getKey(), t.missed, t.covered, pct);
        }
    }

    static Map<String, Totals> aggregate(Path xml) throws Exception {
        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);
        Document doc = f.newDocumentBuilder().parse(xml.toFile());
        Element root = doc.getDocumentElement();
        NodeList counters = root.getElementsByTagNameNS(NS, "counter");
        if (counters.getLength() == 0) {
            counters = root.getElementsByTagName("counter");
        }
        Map<String, Totals> out = new LinkedHashMap<>();
        for (int i = 0; i < counters.getLength(); i++) {
            Element c = (Element) counters.item(i);
            String type = c.getAttribute("type");
            if (type.isEmpty()) {
                continue;
            }
            int missed = parseInt(c.getAttribute("missed"));
            int covered = parseInt(c.getAttribute("covered"));
            out.merge(type, new Totals(missed, covered), Totals::plus);
        }
        return out;
    }

    private static int parseInt(String s) {
        try {
            return s == null || s.isEmpty() ? 0 : Integer.parseInt(s);
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    private record Totals(int missed, int covered) {
        int total() {
            return missed + covered;
        }

        Totals plus(Totals o) {
            return new Totals(missed + o.missed, covered + o.covered);
        }
    }
}
