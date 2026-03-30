package tools.coverage.delta;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;

import javax.xml.parsers.DocumentBuilderFactory;

import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

/**
 * Compares Cobertura XML reports by aggregating line hit counts per source file.
 * For git-scoped JaCoCo delta coverage, prefer Maven/Gradle delta-coverage plugins (see mapped report).
 */
public final class CoberturaLineDelta {

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            System.err.println("Usage: CoberturaLineDelta <baseline-cobertura.xml> <new-cobertura.xml>");
            System.exit(1);
        }
        Path base = Path.of(args[0]);
        Path next = Path.of(args[1]);
        if (!Files.isRegularFile(base) || !Files.isRegularFile(next)) {
            System.err.println("Both arguments must be files.");
            System.exit(2);
        }
        Map<String, LineStats> a = lineStatsByFilename(base);
        Map<String, LineStats> b = lineStatsByFilename(next);
        System.out.println("baseline: " + base.toAbsolutePath());
        System.out.println("new:      " + next.toAbsolutePath());
        for (String file : unionKeys(a, b)) {
            LineStats sa = a.getOrDefault(file, LineStats.EMPTY);
            LineStats sb = b.getOrDefault(file, LineStats.EMPTY);
            int dcovered = sb.coveredLines - sa.coveredLines;
            int dtotal = sb.totalLines - sa.totalLines;
            System.out.printf("%s covered_lines %d -> %d (delta %+d) | total_lines %d -> %d (delta %+d)%n",
                    file, sa.coveredLines, sb.coveredLines, dcovered, sa.totalLines, sb.totalLines, dtotal);
        }
    }

    private static Iterable<String> unionKeys(Map<String, LineStats> a, Map<String, LineStats> b) {
        LinkedHashMap<String, Boolean> keys = new LinkedHashMap<>();
        a.keySet().forEach(k -> keys.put(k, true));
        b.keySet().forEach(k -> keys.put(k, true));
        return keys.keySet();
    }

    static Map<String, LineStats> lineStatsByFilename(Path xml) throws Exception {
        DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(false);
        Document doc = f.newDocumentBuilder().parse(xml.toFile());
        Map<String, LineStats> perFile = new LinkedHashMap<>();
        NodeList classes = doc.getElementsByTagName("class");
        for (int i = 0; i < classes.getLength(); i++) {
            Element cls = (Element) classes.item(i);
            String filename = cls.getAttribute("filename");
            if (filename.isEmpty()) {
                continue;
            }
            int total = 0;
            int covered = 0;
            NodeList lines = cls.getElementsByTagName("line");
            for (int j = 0; j < lines.getLength(); j++) {
                Element line = (Element) lines.item(j);
                total++;
                int hits = parseInt(line.getAttribute("hits"));
                if (hits > 0) {
                    covered++;
                }
            }
            perFile.merge(filename, new LineStats(total, covered), LineStats::merge);
        }
        return perFile;
    }

    private static int parseInt(String s) {
        try {
            return s == null || s.isEmpty() ? 0 : Integer.parseInt(s.trim());
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    record LineStats(int totalLines, int coveredLines) {
        static final LineStats EMPTY = new LineStats(0, 0);

        LineStats merge(LineStats o) {
            return new LineStats(totalLines + o.totalLines, coveredLines + o.coveredLines);
        }
    }
}
