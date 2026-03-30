package tools.coverage.jqfprobe;

/**
 * Small branchy utility for JQF Zest coverage-guided fuzzing (path exploration).
 */
public final class RouteMath {

	private RouteMath() {
	}

	/** Four disjoint paths by sign / magnitude (used to exercise branch coverage under fuzzing). */
	public static int classify(int x) {
		if (x < 0) {
			return -1;
		}
		if (x == 0) {
			return 0;
		}
		if (x < 10) {
			return 1;
		}
		return 2;
	}
}
