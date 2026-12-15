"""The languages the judge supports. The runner has the matching compile and run commands."""

LANGUAGES = {
    "python": {
        "label": "Python 3.12",
        "time_factor": 1,
        "starter": "import sys\n\n\ndef main():\n    data = sys.stdin.read().split()\n    # Write your solution here\n\n\nmain()\n",
    },
    "cpp": {
        "label": "C++17 (GCC 12)",
        "time_factor": 1,
        "starter": "#include <bits/stdc++.h>\nusing namespace std;\n\nint main() {\n    ios::sync_with_stdio(false);\n    cin.tie(nullptr);\n    // Write your solution here\n    return 0;\n}\n",
    },
    "java": {
        "label": "Java 21",
        "time_factor": 2,  # starting the Java virtual machine alone takes a few hundred milliseconds
        "starter": "import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n        Scanner in = new Scanner(System.in);\n        // Write your solution here\n    }\n}\n",
    },
}
