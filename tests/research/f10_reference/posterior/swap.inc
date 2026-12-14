/* One pair per bin after the normal frame header. The only native
 * sentinel is (-1, -1). The tracker and RES have already run. */
{
    float pair[2];
    const float observation[] = {power, noise, res_gain};
    if (fread(pair, sizeof(pair), 1, stdin) != 1) exit(7);
    if (pair[0] == -1.0f && pair[1] == -1.0f) {
        pair[0] = power;
        pair[1] = noise;
    }
    if (!isfinite(pair[0]) || !isfinite(pair[1]) || pair[0] <= 0 || pair[1] < 0)
        exit(8);
    post = pair[0] / (pair[1] + 1.0e-12f);
    if (!isfinite(post)) exit(9);
    if (fwrite(observation, sizeof(observation), 1, stderr) != 1) exit(10);
}
