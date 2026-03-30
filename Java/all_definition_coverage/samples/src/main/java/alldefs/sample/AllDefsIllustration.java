/*
 * Pedagogical sample: explicit definition-use pairs and branch-sensitive paths.
 *
 * All-definitions intuition:
 *   - Each assignment to v is a "definition" of v.
 *   - Each read of v is a "use".
 *   - All-defs coverage: for every definition d of v, at least one test executes a path from d
 *     to some use of v (criteria variants: all-DU-paths, etc.).
 */
package alldefs.sample;

public final class AllDefsIllustration {

	private AllDefsIllustration() {
	}

	/**
	 * branchA true: mid is redefined; sum uses that def.
	 * branchA false: mid stays 0; return uses the initial def of mid.
	 */
	public static int branchSensitiveSum(boolean branchA, int base, int midSeed) {
		int mid = 0;
		if (branchA) {
			mid = midSeed * 2;
			return base + mid;
		}
		return base + mid;
	}

	/**
	 * Nullable boundary: y is updated only when x != null.
	 */
	public static int nullishFlow(Integer x) {
		int y = 0;
		if (x != null) {
			y = x + 1;
		}
		return y;
	}
}
