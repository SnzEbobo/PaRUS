#pragma once
#include <Arduino.h>
#include <math.h>

class PolarEngine {
private:
    static constexpr int NUM_TWS = 8;
    static constexpr int NUM_TWA = 12;
    const float tws_grid[NUM_TWS] = {6.0f, 8.0f, 10.0f, 12.0f, 14.0f, 16.0f, 20.0f, 25.0f};
    const float twa_grid[NUM_TWA] = {32.0f, 36.0f, 40.0f, 45.0f, 52.0f, 60.0f, 75.0f, 90.0f, 110.0f, 135.0f, 150.0f, 175.0f};
    const float polar_bs[NUM_TWA][NUM_TWS] = {
        {4.10f, 5.15f, 5.85f, 6.20f, 6.40f, 6.50f, 6.60f, 6.65f},
        {4.55f, 5.65f, 6.30f, 6.62f, 6.80f, 6.90f, 7.00f, 7.05f},
        {4.90f, 6.05f, 6.65f, 6.95f, 7.12f, 7.22f, 7.35f, 7.42f},
        {5.25f, 6.40f, 6.95f, 7.25f, 7.42f, 7.55f, 7.70f, 7.80f},
        {5.60f, 6.75f, 7.25f, 7.55f, 7.75f, 7.90f, 8.10f, 8.25f},
        {5.85f, 7.00f, 7.48f, 7.80f, 8.05f, 8.25f, 8.55f, 8.75f},
        {6.05f, 7.20f, 7.70f, 8.10f, 8.45f, 8.80f, 9.35f, 9.80f},
        {5.95f, 7.15f, 7.75f, 8.25f, 8.75f, 9.25f, 10.10f, 10.90f},
        {5.65f, 6.95f, 7.65f, 8.30f, 8.95f, 9.65f, 10.95f, 12.20f},
        {4.95f, 6.30f, 7.20f, 7.95f, 8.75f, 9.60f, 11.40f, 13.50f},
        {4.35f, 5.65f, 6.65f, 7.45f, 8.25f, 9.15f, 11.05f, 13.30f},
        {3.70f, 4.85f, 5.85f, 6.70f, 7.50f, 8.35f, 10.15f, 12.40f}
    };
    int findIndex(const float* arr, int size, float val) const {
        if (val <= arr[0]) return 0;
        if (val >= arr[size - 1]) return size - 2;
        for (int i = 0; i < size - 1; i++) { if (val >= arr[i] && val <= arr[i + 1]) return i; }
        return 0;
    }
public:
    struct PerformanceMetrics { float target_bs, polar_pct, target_twa, target_vmg, vmg_pct; };
    float getTargetBS(float tws, float abs_twa) const {
        float w = constrain(tws, tws_grid[0], tws_grid[NUM_TWS - 1]);
        float a = constrain(abs_twa, twa_grid[0], twa_grid[NUM_TWA - 1]);
        int iw = findIndex(tws_grid, NUM_TWS, w), ia = findIndex(twa_grid, NUM_TWA, a);
        float tw = (w - tws_grid[iw]) / (tws_grid[iw + 1] - tws_grid[iw]);
        float ta = (a - twa_grid[ia]) / (twa_grid[ia + 1] - twa_grid[ia]);
        float r1 = polar_bs[ia][iw] * (1.0f - tw) + polar_bs[ia][iw + 1] * tw;
        float r2 = polar_bs[ia + 1][iw] * (1.0f - tw) + polar_bs[ia + 1][iw + 1] * tw;
        return r1 * (1.0f - ta) + r2 * ta;
    }
    PerformanceMetrics evaluate(float tws, float twa, float actual_bs) const {
        PerformanceMetrics res = {0};
        float abs_twa = fabsf(twa); bool is_up = (abs_twa < 90.0f);
        res.target_bs = getTargetBS(tws, abs_twa);
        res.polar_pct = (res.target_bs > 0.1f) ? (actual_bs / res.target_bs) * 100.0f : 0.0f;
        float best_vmg = 0.0f, best_ang = is_up ? 42.0f : 145.0f;
        for (float a = (is_up ? 30.0f : 100.0f); a <= (is_up ? 65.0f : 178.0f); a += 1.0f) {
            float vmg = fabsf(getTargetBS(tws, a) * cosf(a * DEG_TO_RAD));
            if (vmg > best_vmg) { best_vmg = vmg; best_ang = a; }
        }
        res.target_twa = (twa >= 0.0f) ? best_ang : -best_ang; res.target_vmg = best_vmg;
        float act_vmg = fabsf(actual_bs * cosf(abs_twa * DEG_TO_RAD));
        res.vmg_pct = (best_vmg > 0.1f) ? (act_vmg / best_vmg) * 100.0f : 0.0f;
        return res;
    }
};
