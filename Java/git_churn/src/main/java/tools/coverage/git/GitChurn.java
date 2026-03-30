package tools.coverage.git;

import java.io.IOException;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.eclipse.jgit.api.Git;
import org.eclipse.jgit.diff.DiffEntry;
import org.eclipse.jgit.lib.ObjectReader;
import org.eclipse.jgit.lib.Repository;
import org.eclipse.jgit.revwalk.RevCommit;
import org.eclipse.jgit.revwalk.RevWalk;
import org.eclipse.jgit.treewalk.AbstractTreeIterator;
import org.eclipse.jgit.treewalk.CanonicalTreeParser;
/**
 * Counts commits touching each file path (simple churn proxy) using JGit.
 */
public final class GitChurn {

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            System.err.println("Usage: GitChurn <path-to-git-repo-root> [branch-ref e.g. main]");
            System.exit(1);
        }
        Path root = Path.of(args[0]);
        String branch = args.length > 1 ? args[1] : null;
        Map<String, Integer> counts = churnByFile(root, branch);
        List<Map.Entry<String, Integer>> sorted = counts.entrySet().stream()
                .sorted((a, b) -> Integer.compare(b.getValue(), a.getValue()))
                .collect(Collectors.toList());
        System.out.println("Repository: " + root.toAbsolutePath());
        for (Map.Entry<String, Integer> e : sorted) {
            System.out.println(e.getValue() + "\t" + e.getKey());
        }
    }

    static Map<String, Integer> churnByFile(Path repoRoot, String branch) throws Exception {
        Map<String, Integer> counts = new HashMap<>();
        try (Git git = Git.open(repoRoot.toFile())) {
            Repository repo = git.getRepository();
            Iterable<RevCommit> log = branch == null || branch.isBlank()
                    ? git.log().all().call()
                    : git.log().add(repo.resolve(branch)).call();
            for (RevCommit commit : log) {
                if (commit.getParentCount() == 0) {
                    continue;
                }
                RevCommit parent = parseCommit(repo, commit.getParent(0));
                List<DiffEntry> diffs = diff(repo, git, parent, commit);
                for (DiffEntry d : diffs) {
                    String p = pathOf(d);
                    if (p != null && !p.equals(DiffEntry.DEV_NULL)) {
                        counts.merge(p, 1, Integer::sum);
                    }
                }
            }
        }
        return counts;
    }

    private static RevCommit parseCommit(Repository repo, org.eclipse.jgit.lib.ObjectId id) throws IOException {
        try (RevWalk walk = new RevWalk(repo)) {
            return walk.parseCommit(id);
        }
    }

    private static List<DiffEntry> diff(Repository repo, Git git, RevCommit oldC, RevCommit newC) throws Exception {
        AbstractTreeIterator oldTree = prepareTreeParser(repo, oldC);
        AbstractTreeIterator newTree = prepareTreeParser(repo, newC);
        return git.diff().setOldTree(oldTree).setNewTree(newTree).call();
    }

    private static AbstractTreeIterator prepareTreeParser(Repository repository, RevCommit commit) throws IOException {
        try (RevWalk walk = new RevWalk(repository)) {
            org.eclipse.jgit.revwalk.RevTree tree = walk.parseTree(commit.getTree().getId());
            CanonicalTreeParser parser = new CanonicalTreeParser();
            try (ObjectReader reader = repository.newObjectReader()) {
                parser.reset(reader, tree.getId());
            }
            return parser;
        }
    }

    private static String pathOf(DiffEntry d) {
        if (DiffEntry.ChangeType.DELETE.equals(d.getChangeType())) {
            return d.getOldPath();
        }
        return d.getNewPath();
    }
}
