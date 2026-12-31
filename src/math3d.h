#pragma once
#include <cmath>
#include <algorithm>
#include <cstdint>

namespace math3d {

constexpr float PI = 3.14159265358979323846f;
constexpr float TWO_PI = 6.28318530717958647692f;
constexpr float DEG2RAD = PI / 180.0f;
constexpr float RAD2DEG = 180.0f / PI;

inline float clampf(float v, float lo, float hi) {
    return v < lo ? lo : (v > hi ? hi : v);
}

inline float lerpf(float a, float b, float t) {
    return a + (b - a) * t;
}

inline float signf(float v) {
    return (v > 0.0f) ? 1.0f : ((v < 0.0f) ? -1.0f : 0.0f);
}

struct Vec3 {
    float x = 0.0f, y = 0.0f, z = 0.0f;

    Vec3() = default;
    constexpr Vec3(float x_, float y_, float z_) : x(x_), y(y_), z(z_) {}

    Vec3 operator+(const Vec3& r) const { return {x + r.x, y + r.y, z + r.z}; }
    Vec3 operator-(const Vec3& r) const { return {x - r.x, y - r.y, z - r.z}; }
    Vec3 operator-() const { return {-x, -y, -z}; }
    Vec3 operator*(float s) const { return {x * s, y * s, z * s}; }
    Vec3 operator/(float s) const { float inv = 1.0f / s; return {x * inv, y * inv, z * inv}; }

    Vec3& operator+=(const Vec3& r) { x += r.x; y += r.y; z += r.z; return *this; }
    Vec3& operator-=(const Vec3& r) { x -= r.x; y -= r.y; z -= r.z; return *this; }
    Vec3& operator*=(float s) { x *= s; y *= s; z *= s; return *this; }

    float dot(const Vec3& r) const { return x * r.x + y * r.y + z * r.z; }
    Vec3 cross(const Vec3& r) const {
        return {
            y * r.z - z * r.y,
            z * r.x - x * r.z,
            x * r.y - y * r.x
        };
    }
    float lengthSq() const { return x * x + y * y + z * z; }
    float length() const { return std::sqrt(lengthSq()); }
    Vec3 normalized() const {
        float l = length();
        return (l > 1e-8f) ? (*this / l) : Vec3(0.0f, 1.0f, 0.0f);
    }
};

inline Vec3 operator*(float s, const Vec3& v) { return v * s; }

struct Vec4 {
    float x = 0.0f, y = 0.0f, z = 0.0f, w = 1.0f;
    Vec4() = default;
    constexpr Vec4(float x_, float y_, float z_, float w_) : x(x_), y(y_), z(z_), w(w_) {}
    constexpr Vec4(const Vec3& v, float w_) : x(v.x), y(v.y), z(v.z), w(w_) {}
};

struct Mat3 {
    // Column-major 3x3
    float m[9] = {
        1, 0, 0,
        0, 1, 0,
        0, 0, 1
    };

    static Mat3 identity() { return Mat3{}; }

    static Mat3 diag(float d0, float d1, float d2) {
        Mat3 r{};
        r.m[0] = d0; r.m[4] = d1; r.m[8] = d2;
        return r;
    }

    Vec3 col(int c) const { return {m[c * 3 + 0], m[c * 3 + 1], m[c * 3 + 2]}; }

    Vec3 operator*(const Vec3& v) const {
        return {
            m[0] * v.x + m[3] * v.y + m[6] * v.z,
            m[1] * v.x + m[4] * v.y + m[7] * v.z,
            m[2] * v.x + m[5] * v.y + m[8] * v.z
        };
    }

    Mat3 operator*(const Mat3& b) const {
        Mat3 r{};
        for (int c = 0; c < 3; ++c) {
            for (int row = 0; row < 3; ++row) {
                r.m[c * 3 + row] =
                    m[0 * 3 + row] * b.m[c * 3 + 0] +
                    m[1 * 3 + row] * b.m[c * 3 + 1] +
                    m[2 * 3 + row] * b.m[c * 3 + 2];
            }
        }
        return r;
    }

    Mat3 transposed() const {
        Mat3 r{};
        for (int c = 0; c < 3; ++c)
            for (int row = 0; row < 3; ++row)
                r.m[c * 3 + row] = m[row * 3 + c];
        return r;
    }
};

struct Quat {
    float x = 0.0f, y = 0.0f, z = 0.0f, w = 1.0f;

    Quat() = default;
    constexpr Quat(float x_, float y_, float z_, float w_) : x(x_), y(y_), z(z_), w(w_) {}

    static Quat fromAxisAngle(const Vec3& axis, float angleRad) {
        Vec3 n = axis.normalized();
        float half = 0.5f * angleRad;
        float s = std::sin(half);
        return {n.x * s, n.y * s, n.z * s, std::cos(half)};
    }

    Quat normalized() const {
        float l = std::sqrt(x * x + y * y + z * z + w * w);
        if (l < 1e-8f) return {0, 0, 0, 1};
        float inv = 1.0f / l;
        return {x * inv, y * inv, z * inv, w * inv};
    }

    Quat conjugate() const { return {-x, -y, -z, w}; }

    Quat operator*(const Quat& r) const {
        return {
            w * r.x + x * r.w + y * r.z - z * r.y,
            w * r.y - x * r.z + y * r.w + z * r.x,
            w * r.z + x * r.y - y * r.x + z * r.w,
            w * r.w - x * r.x - y * r.y - z * r.z
        };
    }

    Vec3 rotate(const Vec3& v) const {
        Vec3 qv(x, y, z);
        Vec3 t = 2.0f * qv.cross(v);
        return v + w * t + qv.cross(t);
    }

    Vec3 rotateInv(const Vec3& v) const {
        return conjugate().rotate(v);
    }

    Mat3 toMat3() const {
        Mat3 r{};
        float xx = x * x, yy = y * y, zz = z * z;
        float xy = x * y, xz = x * z, yz = y * z;
        float wx = w * x, wy = w * y, wz = w * z;

        r.m[0] = 1.0f - 2.0f * (yy + zz);
        r.m[1] = 2.0f * (xy + wz);
        r.m[2] = 2.0f * (xz - wy);

        r.m[3] = 2.0f * (xy - wz);
        r.m[4] = 1.0f - 2.0f * (xx + zz);
        r.m[5] = 2.0f * (yz + wx);

        r.m[6] = 2.0f * (xz + wy);
        r.m[7] = 2.0f * (yz - wx);
        r.m[8] = 1.0f - 2.0f * (xx + yy);
        return r;
    }
};

struct Mat4 {
    // Column-major 4x4 for GLSL / Vulkan
    float m[16] = {
        1, 0, 0, 0,
        0, 1, 0, 0,
        0, 0, 1, 0,
        0, 0, 0, 1
    };

    static Mat4 identity() { return Mat4{}; }

    static Mat4 translate(const Vec3& t) {
        Mat4 r{};
        r.m[12] = t.x;
        r.m[13] = t.y;
        r.m[14] = t.z;
        return r;
    }

    static Mat4 scale(const Vec3& s) {
        Mat4 r{};
        r.m[0] = s.x;
        r.m[5] = s.y;
        r.m[10] = s.z;
        return r;
    }

    static Mat4 fromQuat(const Quat& q) {
        Mat3 r3 = q.toMat3();
        Mat4 r{};
        r.m[0] = r3.m[0]; r.m[1] = r3.m[1]; r.m[2]  = r3.m[2];  r.m[3]  = 0.0f;
        r.m[4] = r3.m[3]; r.m[5] = r3.m[4]; r.m[6]  = r3.m[5];  r.m[7]  = 0.0f;
        r.m[8] = r3.m[6]; r.m[9] = r3.m[7]; r.m[10] = r3.m[8];  r.m[11] = 0.0f;
        return r;
    }

    static Mat4 fromTRS(const Vec3& pos, const Quat& rot, const Vec3& scl) {
        Mat3 r3 = rot.toMat3();
        Mat4 r{};
        r.m[0]  = r3.m[0] * scl.x; r.m[1]  = r3.m[1] * scl.x; r.m[2]  = r3.m[2] * scl.x; r.m[3]  = 0.0f;
        r.m[4]  = r3.m[3] * scl.y; r.m[5]  = r3.m[4] * scl.y; r.m[6]  = r3.m[5] * scl.y; r.m[7]  = 0.0f;
        r.m[8]  = r3.m[6] * scl.z; r.m[9]  = r3.m[7] * scl.z; r.m[10] = r3.m[8] * scl.z; r.m[11] = 0.0f;
        r.m[12] = pos.x;           r.m[13] = pos.y;           r.m[14] = pos.z;           r.m[15] = 1.0f;
        return r;
    }

    // Align local Y axis from point A to point B with radius/thickness (optional refAxis avoids world-yaw twist!)
    static Mat4 alignYSegment(
        const Vec3& a,
        const Vec3& b,
        float radiusX,
        float radiusZ,
        float spinAngleY = 0.0f,
        const Vec3& refHint = Vec3(0.0f, 0.0f, 0.0f)
    ) {
        Vec3 diff = b - a;
        float len = diff.length();
        if (len < 1e-6f) {
            return fromTRS(a, Quat{}, Vec3(radiusX, 0.0001f, radiusZ));
        }
        Vec3 up = diff / len;
        Vec3 ref = refHint;
        if (ref.lengthSq() < 0.01f || std::fabs(up.dot(ref.normalized())) > 0.96f) {
            ref = (std::fabs(up.y) < 0.92f) ? Vec3(0.0f, 1.0f, 0.0f) : Vec3(1.0f, 0.0f, 0.0f);
        }
        Vec3 right = ref.cross(up).normalized();
        Vec3 fwd = up.cross(right).normalized();

        if (std::fabs(spinAngleY) > 1e-6f) {
            float c = std::cos(spinAngleY);
            float s = std::sin(spinAngleY);
            Vec3 r2 = right * c + fwd * s;
            Vec3 f2 = -right * s + fwd * c;
            right = r2;
            fwd = f2;
        }

        Vec3 mid = (a + b) * 0.5f;
        Mat4 r{};
        r.m[0]  = right.x * radiusX; r.m[1]  = right.y * radiusX; r.m[2]  = right.z * radiusX; r.m[3]  = 0.0f;
        r.m[4]  = up.x    * len;     r.m[5]  = up.y    * len;     r.m[6]  = up.z    * len;     r.m[7]  = 0.0f;
        r.m[8]  = fwd.x   * radiusZ; r.m[9]  = fwd.y   * radiusZ; r.m[10] = fwd.z   * radiusZ; r.m[11] = 0.0f;
        r.m[12] = mid.x;             r.m[13] = mid.y;             r.m[14] = mid.z;             r.m[15] = 1.0f;
        return r;
    }

    static Mat4 lookAt(const Vec3& eye, const Vec3& target, const Vec3& worldUp) {
        Vec3 f = (target - eye).normalized();
        Vec3 s = f.cross(worldUp).normalized();
        Vec3 u = s.cross(f);

        Mat4 r{};
        r.m[0] = s.x;  r.m[4] = s.y;  r.m[8]  = s.z;  r.m[12] = -s.dot(eye);
        r.m[1] = u.x;  r.m[5] = u.y;  r.m[9]  = u.z;  r.m[13] = -u.dot(eye);
        r.m[2] = -f.x; r.m[6] = -f.y; r.m[10] = -f.z; r.m[14] =  f.dot(eye);
        r.m[3] = 0.0f; r.m[7] = 0.0f; r.m[11] = 0.0f; r.m[15] = 1.0f;
        return r;
    }

    // Vulkan clip space: Y inverted, Z in [0, 1]
    static Mat4 perspectiveVk(float fovYRad, float aspect, float zNear, float zFar) {
        float f = 1.0f / std::tan(0.5f * fovYRad);
        Mat4 r{};
        for (int i = 0; i < 16; ++i) r.m[i] = 0.0f;
        r.m[0]  = f / aspect;
        r.m[5]  = -f; // Vulkan Y-down clip space
        r.m[10] = zFar / (zNear - zFar);
        r.m[11] = -1.0f;
        r.m[14] = (zNear * zFar) / (zNear - zFar);
        return r;
    }

    Mat4 operator*(const Mat4& b) const {
        Mat4 r{};
        for (int c = 0; c < 4; ++c) {
            for (int row = 0; row < 4; ++row) {
                r.m[c * 4 + row] =
                    m[0 * 4 + row] * b.m[c * 4 + 0] +
                    m[1 * 4 + row] * b.m[c * 4 + 1] +
                    m[2 * 4 + row] * b.m[c * 4 + 2] +
                    m[3 * 4 + row] * b.m[c * 4 + 3];
            }
        }
        return r;
    }
};

} // namespace math3d
