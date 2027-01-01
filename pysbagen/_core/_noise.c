/* Optional block implementation of PinkNoiseGenerator.next_sample.
 * Keep all state on the Python generator so calls can alternate freely.
 */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <string.h>

enum { BANDS = 9, SCALE = 3276, MODULUS = 131074 };

/* Explicit two's-complement wrap, with no signed overflow. */
static inline int64_t wrap32(int64_t value) {
    return (int64_t)(uint32_t)(value + INT64_C(2147483648)) - INT64_C(2147483648);
}

/* Python floors negative quotients. Signed C division would round toward zero. */
static inline int64_t floor_shift(int64_t value, unsigned bits) {
    return value >= 0 ? value >> bits : -1 - ((-1 - value) >> bits);
}

static inline int64_t target(uint32_t *seed) {
    *seed = (*seed * 75u) % MODULUS;
    return ((int64_t)*seed - 65535) * SCALE;
}

/* Copy the nine band states before releasing the interpreter lock. */
static int read_bands(PyObject *list, int64_t *dest) {
    if (PyList_GET_SIZE(list) != BANDS) {
        PyErr_SetString(PyExc_ValueError, "Expected nine noise bands");
        return 0;
    }
    for (int i = 0; i < BANDS; ++i) {
        dest[i] = PyLong_AsLongLong(PyList_GET_ITEM(list, i));
        if (PyErr_Occurred()) return 0;
        if (dest[i] < INT32_MIN || dest[i] > INT32_MAX) {
            PyErr_SetString(PyExc_OverflowError, "Noise state exceeds 32 bits");
            return 0;
        }
    }
    return 1;
}

static PyObject *block(PyObject *self, PyObject *args) {
    Py_ssize_t n;
    unsigned int seed_arg, offset;
    PyObject *values, *steps;
    int64_t val[BANDS], inc[BANDS];
    if (!PyArg_ParseTuple(args, "nIIO!O!:block", &n, &seed_arg, &offset,
                          &PyList_Type, &values, &PyList_Type, &steps)) return NULL;
    if (n < 0 || n > PY_SSIZE_T_MAX / (Py_ssize_t)sizeof(int64_t)) {
        PyErr_SetString(PyExc_ValueError, "Invalid block size");
        return NULL;
    }
    if (!read_bands(values, val) || !read_bands(steps, inc)) return NULL;

    PyObject *data = PyByteArray_FromStringAndSize(NULL, n * sizeof(int64_t));
    if (data == NULL) return NULL;
    char *out = PyByteArray_AS_STRING(data);
    uint32_t seed = seed_arg % MODULUS;

    Py_BEGIN_ALLOW_THREADS
    for (Py_ssize_t frame = 0; frame < n; ++frame, ++offset) {
        int64_t total = target(&seed);
        /* Only bands corresponding to trailing one bits get new targets. */
        for (unsigned i = 0; i < BANDS && (offset & (1u << i)); ++i)
            inc[i] = floor_shift(target(&seed) - val[i], i + 1);
        for (int i = 0; i < BANDS; ++i) {
            val[i] = wrap32(val[i] + inc[i]);
            total += val[i];
        }
        /* Modular addition permits one wrap at the end of the sum. */
        int64_t sample = floor_shift(wrap32(total), 12);
        memcpy(out + frame * sizeof(sample), &sample, sizeof(sample));
    }
    Py_END_ALLOW_THREADS

    for (int i = 0; i < BANDS; ++i) {
        PyObject *v = PyLong_FromLongLong(val[i]);
        PyObject *s = PyLong_FromLongLong(inc[i]);
        if (!v || !s) {
            Py_XDECREF(v);
            Py_XDECREF(s);
            Py_DECREF(data);
            return NULL;
        }
        if (PyList_SetItem(values, i, v) < 0) {
            Py_DECREF(s);
            Py_DECREF(data);
            return NULL;
        }
        if (PyList_SetItem(steps, i, s) < 0) {
            Py_DECREF(data);
            return NULL;
        }
    }
    return Py_BuildValue("NI", data, (unsigned int)seed);
}

static PyMethodDef methods[] = {
    {"block", block, METH_VARARGS, "Generate native int64 samples and update band state."},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_noise", "Fixed-point pink noise blocks.", -1, methods
};

PyMODINIT_FUNC PyInit__noise(void) {
    return PyModule_Create(&module);
}
