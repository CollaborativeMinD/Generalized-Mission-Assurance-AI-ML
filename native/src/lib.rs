use pyo3::prelude::*;
use pyo3::types::{PyBool, PyDict, PyFloat, PyInt, PyList, PyString};

// Return true only for the canonical encoder's exact built-in types. A false
// result delegates to its original validator, including its exception semantics.
// The depth cap bounds native stack use even for self-referential containers.
fn supported(item: &Bound<'_, PyAny>, depth: usize) -> bool {
    if depth >= 32 {
        return false;
    }
    if item.is_none() || item.is_exact_instance_of::<PyString>()
        || item.is_exact_instance_of::<PyInt>() || item.is_exact_instance_of::<PyBool>()
    {
        return true;
    }
    if let Ok(number) = item.cast_exact::<PyFloat>() {
        return number.value().is_finite();
    }
    if let Ok(list) = item.cast_exact::<PyList>() {
        return list.iter().all(|child| supported(&child, depth + 1));
    }
    if let Ok(dict) = item.cast_exact::<PyDict>() {
        return dict.iter().all(|(key, child)| {
            key.is_exact_instance_of::<PyString>() && supported(&child, depth + 1)
        });
    }
    false
}

#[pyfunction]
fn known_canonical(item: &Bound<'_, PyAny>) -> bool {
    supported(item, 0)
}

#[pymodule]
fn aps_canonical(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(known_canonical, module)?)
}
