/*
 * First process in every sandbox container. It starts the student's program, waits for it, and then adds one line
 * to stderr that tells the runner the CPU time, the peak memory and how often the kernel's out-of-memory killer
 * acted in this container.
 *
 * When the program ends, processes that it left behind are killed before the line is written. Otherwise they could
 * still print something after it, and the runner would not find the line at the end.
 *
 * The program cannot stop this process: inside a container, process 1 ignores signals from the other processes.
 * A program can print a fake line, but the runner only reads the last one, which is always ours. The time limit and
 * the verdict never depend on the time or memory printed here.
 */
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

static long oom_kills(void) {
    char line[128];
    long count = 0;
    FILE *events = fopen("/sys/fs/cgroup/memory.events", "r");
    if (!events) return 0;
    while (fgets(line, sizeof line, events))
        if (sscanf(line, "oom_kill %ld", &count) == 1) break;
    fclose(events);
    return count;
}

int main(int argc, char **argv) {
    if (argc < 2) return 127;
    pid_t child = fork();
    if (child < 0) return 127;
    if (child == 0) {
        execvp(argv[1], argv + 1);
        _exit(127);
    }
    int status = 0;
    pid_t done;
    while ((done = wait(&status)) != child)   /* also collects orphans of the student's program */
        if (done < 0) return 127;

    kill(-1, SIGKILL);          /* everything in this container except this process */
    while (wait(NULL) > 0) {}   /* returns an error when nobody is left */

    struct rusage use;
    getrusage(RUSAGE_CHILDREN, &use);
    long cpu_ms = (use.ru_utime.tv_sec + use.ru_stime.tv_sec) * 1000
                + (use.ru_utime.tv_usec + use.ru_stime.tv_usec) / 1000;
    char line[128];
    int size = snprintf(line, sizeof line, "\n@@sandbox cpu_ms=%ld memory_kb=%ld oom_kills=%ld\n",
                        cpu_ms, use.ru_maxrss, oom_kills());
    if (write(2, line, size) < 0) return 127;
    return WIFSIGNALED(status) ? 128 + WTERMSIG(status) : WEXITSTATUS(status);
}
