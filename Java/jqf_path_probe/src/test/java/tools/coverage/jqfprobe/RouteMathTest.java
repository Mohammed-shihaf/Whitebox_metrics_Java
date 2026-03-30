package tools.coverage.jqfprobe;

import org.junit.Assert;
import org.junit.runner.RunWith;

import edu.berkeley.cs.jqf.fuzz.Fuzz;
import edu.berkeley.cs.jqf.fuzz.JQF;

/**
 * JQF fuzz driver: Zest biases inputs toward new bytecode coverage (path discovery).
 */
@RunWith(JQF.class)
public class RouteMathTest {

	@Fuzz
	public void fuzzClassify(int x) {
		int r = RouteMath.classify(x);
		Assert.assertTrue("classify in {-1,0,1,2}", r >= -1 && r <= 2);
	}
}
