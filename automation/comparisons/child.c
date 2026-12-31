// Linux. Fork from a minimal process. Memory used downloading tools in the
// coordinator must never become the measured program's inherited RSS floor.
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
int main(int argc, char **argv) {
    if (argc < 3) return 2;
    struct timespec start, end;
    struct rusage usage;
    if (clock_gettime(CLOCK_MONOTONIC, &start)) return 3;
    pid_t pid = fork();
    if (pid < 0) return 4;
    if (!pid) {
        execvp(argv[2], argv + 2);
        perror(argv[2]);
        _exit(127);
    }
    int status;
    while (wait4(pid, &status, 0, &usage) < 0) if (errno != EINTR) return 5;
    if (clock_gettime(CLOCK_MONOTONIC, &end)) return 6;
    if (!WIFEXITED(status) || WEXITSTATUS(status)) return 7;
    double ms = 1000.0 * (end.tv_sec-start.tv_sec) + (end.tv_nsec-start.tv_nsec)/1e6;
    FILE *data = fopen(argv[1],"w");
    if (!data) return 8;
    fprintf(data, "%.6f %ld\n",ms,usage.ru_maxrss);
    return fclose(data) != 0;
}
