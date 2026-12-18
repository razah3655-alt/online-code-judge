"""Ten demo problems.

"solve" calculates the expected outputs. The reference solution is written separately, often in another language,
and the platform runs it against every case before the problem is published. A mistake in one of them is noticed.
"""
import random
from collections import Counter
from statistics import fmean, pstdev

rng = random.Random(48285)  # fixed, so every installation gets the same test cases


def numbers(count: int, low: int, high: int) -> str:
    return f"{count}\n{' '.join(str(rng.randint(low, high)) for _ in range(count))}\n"


def ints(text: str) -> list[int]:
    return [int(x) for x in text.split()]


def fizzbuzz(text: str) -> str:
    words = []
    for i in range(1, int(text) + 1):
        words.append("Fizz" * (i % 3 == 0) + "Buzz" * (i % 5 == 0) or str(i))
    return "\n".join(words)


def is_prime(text: str) -> str:
    n = int(text)
    return "YES" if n > 1 and all(n % d for d in range(2, int(n ** 0.5) + 1)) else "NO"


def balanced(text: str) -> str:
    stack = []
    for char in text.strip():
        if char in "([{":
            stack.append(char)
        elif not stack or stack.pop() + char not in ("()", "[]", "{}"):
            return "NO"
    return "NO" if stack else "YES"


def has_pair(text: str) -> str:
    _, target, *values = ints(text)
    seen = set()
    for value in values:
        if target - value in seen:
            return "YES"
        seen.add(value)
    return "NO"


def top_word(text: str) -> str:
    word, count = min(Counter(text.split()).items(), key=lambda item: (-item[1], item[0]))
    return f"{word} {count}"


def longest_increasing(text: str) -> str:
    from bisect import bisect_left
    tails = []
    for value in ints(text)[1:]:
        spot = bisect_left(tails, value)
        tails[spot:spot + 1] = [value]
    return str(len(tails))


def words(count: int) -> str:
    return " ".join(rng.choice(["red", "green", "blue", "black", "white"]) for _ in range(count)) + "\n"


def pair_input(values: list[int], target: int) -> str:
    return f"{len(values)} {target}\n{' '.join(map(str, values))}\n"


PY_READ = "import sys\ndata = sys.stdin.read().split()\n"
CPP = "#include <bits/stdc++.h>\nusing namespace std;\nint main() {\n    ios::sync_with_stdio(false);\n    cin.tie(nullptr);\n"

# Each entry: the fields of the problem, "solve", two public inputs and eight hidden inputs.
PROBLEMS = [
    dict(
        title="Sum of Two Numbers", difficulty="easy", tags=["math", "beginner"], marks=10,
        statement="Read two integers and print their **sum**.",
        input_format="One line with two integers `a` and `b`.", output_format="One integer: `a + b`.",
        constraints="-10^18 <= a, b <= 10^18", reference_language="python",
        reference_code="a, b = map(int, input().split())\nprint(a + b)\n",
        solve=lambda t: str(sum(ints(t))),
        public=["2 3\n", "10 -4\n"],
        hidden=["0 0\n", "-5 -7\n", "1 999999999\n", "2147483647 1\n", "-2147483648 -1\n", "123456789 987654321\n",
                "1000000000000000000 1000000000000000000\n", "-1000000000000000000 1000000000000000000\n"],
    ),
    dict(
        title="Largest Number", difficulty="easy", tags=["arrays", "beginner"], marks=10,
        statement="Find the **largest** number in a list.",
        input_format="The first line has `n`. The second line has `n` integers.",
        output_format="The largest integer.", constraints="1 <= n <= 100000\n-10^9 <= value <= 10^9",
        reference_language="cpp",
        reference_code=CPP + "    int n;\n    cin >> n;\n    long long best = LLONG_MIN, x;\n"
                             "    while (n--) { cin >> x; best = max(best, x); }\n    cout << best << '\\n';\n}\n",
        solve=lambda t: str(max(ints(t)[1:])),
        public=["5\n3 9 2 7 1\n", "3\n-4 -2 -9\n"],
        hidden=["1\n-1000000000\n", "1\n0\n", "4\n5 5 5 5\n", "2\n1000000000 -1000000000\n",
                numbers(10, -50, 50), numbers(1000, -10**9, -1), numbers(50000, -10**9, 10**9),
                numbers(100000, -10**9, 10**9)],
    ),
    dict(
        title="Reverse a Line", difficulty="easy", tags=["strings"], marks=10,
        statement="Print the given line **backwards**. The line can contain spaces.",
        input_format="One line of text.", output_format="The same line in reverse order.",
        constraints="1 <= length <= 100000\nThe line starts and ends with a letter or digit.",
        reference_language="java",
        reference_code="import java.io.*;\n\npublic class Main {\n    public static void main(String[] args) throws IOException {\n"
                       "        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));\n"
                       "        System.out.println(new StringBuilder(in.readLine()).reverse());\n    }\n}\n",
        solve=lambda t: t.rstrip("\n")[::-1],
        public=["hello\n", "online judge\n"],
        hidden=["a\n", "ab\n", "level\n", "Hello, World 42\n", "a  b   c\n", "0123456789\n",
                "The quick brown fox jumps over the lazy dog\n",
                "".join(rng.choice("abcdefghij") for _ in range(100000)) + "\n"],
    ),
    dict(
        title="FizzBuzz", difficulty="easy", tags=["loops", "beginner"], marks=10,
        statement="Print the numbers from 1 to `n`, one per line. Print `Fizz` instead of multiples of 3, `Buzz` instead "
                  "of multiples of 5 and `FizzBuzz` instead of multiples of both.",
        input_format="One integer `n`.", output_format="`n` lines.", constraints="1 <= n <= 10000",
        reference_language="python",
        reference_code="for i in range(1, int(input()) + 1):\n    if i % 15 == 0:\n        print('FizzBuzz')\n"
                       "    elif i % 3 == 0:\n        print('Fizz')\n    elif i % 5 == 0:\n        print('Buzz')\n"
                       "    else:\n        print(i)\n",
        solve=fizzbuzz, public=["5\n", "15\n"],
        hidden=["1\n", "2\n", "3\n", "14\n", "16\n", "100\n", "999\n", "10000\n"],
    ),
    dict(
        title="Prime Check", difficulty="easy", tags=["math", "number theory"], marks=15,
        # The only demo problem that stops at the first failed test case, so a slow or endless solution gets its
        # verdict after one time limit instead of ten. The other problems run every case (see docs/decisions.md).
        stop_on_first_failure=True,
        statement="Decide whether `n` is a **prime number**.",
        input_format="One integer `n`.", output_format="`YES` if `n` is prime, otherwise `NO`.",
        constraints="0 <= n <= 10^12", reference_language="cpp",
        marking_notes="Trial division up to the square root is expected. Testing every number up to n is too slow.",
        reference_code=CPP + "    long long n;\n    cin >> n;\n    bool prime = n > 1;\n"
                             "    for (long long d = 2; prime && d * d <= n; d++) prime = n % d != 0;\n"
                             "    cout << (prime ? \"YES\" : \"NO\") << '\\n';\n}\n",
        solve=is_prime, public=["7\n", "12\n"],
        hidden=["0\n", "1\n", "2\n", "49\n", "7919\n", "1000000007\n", "999966000289\n", "999999999989\n"],
    ),
    dict(
        title="Balanced Brackets", difficulty="medium", tags=["stack", "strings"], marks=15,
        statement="A text of brackets is balanced when every opening bracket is closed by the same kind of bracket in "
                  "the right order. Decide whether the given text is **balanced**.",
        input_format="One line with the characters `()[]{}`.", output_format="`YES` or `NO`.",
        constraints="1 <= length <= 100000", reference_language="python",
        reference_code="pairs = {')': '(', ']': '[', '}': '{'}\nstack = []\nok = True\nfor c in input().strip():\n"
                       "    if c in '([{':\n        stack.append(c)\n    elif not stack or stack.pop() != pairs[c]:\n"
                       "        ok = False\n        break\nprint('YES' if ok and not stack else 'NO')\n",
        solve=balanced, public=["([]{})\n", "([)]\n"],
        hidden=["(\n", ")\n", "()\n", "(((\n", "{[()()]}[]\n", "())(()\n", "(" * 50000 + ")" * 50000 + "\n",
                "[]" * 49999 + "[)\n"],
    ),
    dict(
        title="Pair With Sum", difficulty="medium", tags=["arrays", "hashing"], marks=20,
        statement="Are there **two different positions** in the list whose values add up to `target`?",
        input_format="The first line has `n` and `target`. The second line has `n` integers.",
        output_format="`YES` or `NO`.", constraints="2 <= n <= 100000\n-10^9 <= value, target <= 10^9",
        reference_language="python", time_limit_ms=2000,
        marking_notes="Checking all pairs takes O(n^2) and is too slow for the largest input.",
        reference_code=PY_READ + "target = int(data[1])\nseen = set()\nfound = False\nfor x in map(int, data[2:]):\n"
                                 "    if target - x in seen:\n        found = True\n        break\n    seen.add(x)\n"
                                 "print('YES' if found else 'NO')\n",
        solve=has_pair, public=["4 9\n2 7 11 15\n", "3 10\n1 2 3\n"],
        hidden=["2 8\n4 4\n", "2 8\n4 5\n", "3 8\n4 1 2\n", "3 0\n-5 0 5\n", "2 -3\n-1 -2\n", "2 0\n0 0\n",
                pair_input([2 * i for i in range(100000)], 99999),
                pair_input([2 * i for i in range(99999)] + [99999], 299995)],
    ),
    dict(
        title="Most Frequent Word", difficulty="medium", tags=["strings", "maps"], marks=20,
        statement="Find the word that appears most often and print it with its count. If several words appear equally "
                  "often, choose the one that comes **first in alphabetical order**.",
        input_format="One line of lower case words separated by spaces.", output_format="The word and its count.",
        constraints="1 <= number of words <= 100000", reference_language="java",
        reference_code="import java.io.*;\nimport java.util.*;\n\npublic class Main {\n"
                       "    public static void main(String[] args) throws IOException {\n"
                       "        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));\n"
                       "        TreeMap<String, Integer> count = new TreeMap<>();\n"
                       "        for (String w : in.readLine().trim().split(\" +\")) count.merge(w, 1, Integer::sum);\n"
                       "        String best = \"\";\n        int most = 0;\n"
                       "        for (var e : count.entrySet())\n"
                       "            if (e.getValue() > most) { best = e.getKey(); most = e.getValue(); }\n"
                       "        System.out.println(best + \" \" + most);\n    }\n}\n",
        solve=top_word, public=["red blue red green\n", "cat dog\n"],
        hidden=["one\n", "b a b a\n", "z z y y x\n", "a aa aaa aa\n", "same same same same\n", words(50), words(5000),
                words(100000)],
    ),
    dict(
        title="Average and Spread", difficulty="medium", tags=["math", "floating point"], marks=20,
        statement="Print the **average** and the **population standard deviation** of the numbers. An error of up to "
                  "10^-6 is accepted.",
        input_format="The first line has `n`. The second line has `n` integers.",
        output_format="Two decimal numbers separated by a space.",
        constraints="1 <= n <= 100000\n-10^6 <= value <= 10^6", compare_mode="float", float_tolerance=1e-6,
        reference_language="cpp",
        reference_code=CPP + "    int n;\n    cin >> n;\n    vector<double> v(n);\n    double sum = 0, squares = 0;\n"
                             "    for (double &x : v) { cin >> x; sum += x; }\n    double mean = sum / n;\n"
                             "    for (double x : v) squares += (x - mean) * (x - mean);\n"
                             "    cout << fixed << setprecision(9) << mean << ' ' << sqrt(squares / n) << '\\n';\n}\n",
        solve=lambda t: f"{fmean(ints(t)[1:]):.9f} {pstdev(ints(t)[1:]):.9f}",
        public=["4\n1 2 3 4\n", "3\n10 10 10\n"],
        hidden=["1\n5\n", "2\n-1 1\n", "3\n0 0 1\n", "2\n1000000 -1000000\n", numbers(10, -10, 10),
                numbers(1000, 0, 1000), numbers(50000, -10**6, 10**6), numbers(100000, -10**6, 10**6)],
    ),
    dict(
        title="Longest Increasing Subsequence", difficulty="hard", tags=["dynamic programming", "binary search"],
        marks=30,
        statement="Remove any numbers from the list, without changing the order of the rest, so that the remaining "
                  "numbers are **strictly increasing**. Print the largest possible count of remaining numbers.",
        input_format="The first line has `n`. The second line has `n` integers.", output_format="One integer.",
        constraints="1 <= n <= 100000\n-10^9 <= value <= 10^9", reference_language="cpp",
        marking_notes="O(n log n) is expected. An O(n^2) table is too slow for the largest input.",
        reference_code=CPP + "    int n;\n    cin >> n;\n    vector<long long> tails;\n    long long x;\n    while (n--) {\n"
                             "        cin >> x;\n        auto spot = lower_bound(tails.begin(), tails.end(), x);\n"
                             "        if (spot == tails.end()) tails.push_back(x); else *spot = x;\n    }\n"
                             "    cout << tails.size() << '\\n';\n}\n",
        solve=longest_increasing, public=["6\n10 9 2 5 3 7\n", "4\n1 2 3 4\n"],
        hidden=["1\n0\n", "5\n5 4 3 2 1\n", "5\n7 7 7 7 7\n", "8\n-1 3 -2 4 0 5 1 6\n", numbers(100, -10, 10),
                numbers(5000, -10**9, 10**9), numbers(100000, -10**9, 10**9),
                f"100000\n{' '.join(map(str, range(100000)))}\n"],
    ),
]

# (student number, problem, language, code). Together they show most verdicts and a hard-coded solution.
SAMPLE_SUBMISSIONS = [
    (1, "Sum of Two Numbers", "python", "a, b = map(int, input().split())\nprint(a + b)\n"),
    (1, "Largest Number", "python", "input()\nbest = 0\nfor x in map(int, input().split()):\n    best = max(best, x)\nprint(best)\n"),
    (1, "Prime Check", "cpp", "#include <iostream>\nint main() {\n    long long n;\n    std::cin >> n\n    std::cout << \"YES\";\n}\n"),
    (2, "Sum of Two Numbers", "python",
     "line = input()\nif line == '2 3':\n    print(5)\nelif line == '10 -4':\n    print(6)\nelse:\n    print(0)\n"),
    (2, "Balanced Brackets", "java",
     "import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n"
     "        String s = new Scanner(System.in).next();\n        Deque<Character> stack = new ArrayDeque<>();\n"
     "        for (char c : s.toCharArray()) {\n            if (\"([{\".indexOf(c) >= 0) { stack.push(c); continue; }\n"
     "            char open = stack.pop();\n"
     "            if (\"([{\".indexOf(open) != \")]}\".indexOf(c)) { System.out.println(\"NO\"); return; }\n        }\n"
     "        System.out.println(stack.isEmpty() ? \"YES\" : \"NO\");\n    }\n}\n"),
    (3, "Pair With Sum", "python",
     "n, t = map(int, input().split())\na = list(map(int, input().split()))\n"
     "print('YES' if any(a[i] + a[j] == t for i in range(n) for j in range(i)) else 'NO')\n"),
    (3, "Sum of Two Numbers", "java",
     "import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n"
     "        Scanner in = new Scanner(System.in);\n        System.out.println(in.nextLong() + in.nextLong());\n    }\n}\n"),
    (3, "FizzBuzz", "python", "while True:\n    print('Fizz')\n"),
]
TEST_PROBLEMS = ["Sum of Two Numbers", "Largest Number", "FizzBuzz", "Prime Check", "Balanced Brackets", "Pair With Sum"]
