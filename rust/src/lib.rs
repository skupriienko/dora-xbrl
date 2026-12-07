use pyo3::prelude::*;

/// Validate an ISO 17442 Legal Entity Identifier (LEI) using mod-97-10 checksum.
#[pyfunction]
fn validate_lei_checksum(lei: &str) -> bool {
    if lei.len() != 20
        || !lei.bytes().all(|b| b.is_ascii_alphanumeric())
        || !lei.bytes().skip(18).all(|b| b.is_ascii_digit())
    {
        return false;
    }
    let mut remainder: u64 = 0;
    for b in lei.bytes() {
        let upper = b.to_ascii_uppercase();
        if upper.is_ascii_digit() {
            remainder = (remainder * 10 + u64::from(upper - b'0')) % 97;
        } else {
            let val = u64::from(upper - b'A' + 10);
            remainder = (remainder * 100 + val) % 97;
        }
    }
    remainder == 1
}

/// Batch-validate a list of LEI strings and return indices of invalid entries.
#[pyfunction]
fn batch_find_invalid_leis(leis: Vec<String>) -> Vec<usize> {
    leis.iter()
        .enumerate()
        .filter(|(_, lei)| !validate_lei_checksum(lei))
        .map(|(idx, _)| idx)
        .collect()
}

#[pymodule]
fn dora_roi_core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(validate_lei_checksum, m)?)?;
    m.add_function(wrap_pyfunction!(batch_find_invalid_leis, m)?)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn valid_lei_passes_mod97() {
        assert!(validate_lei_checksum("5493001KJTIIGC8Y1R12"));
        assert!(validate_lei_checksum("5493001kjtiigc8y1r12"));
    }

    #[test]
    fn invalid_lei_fails_mod97() {
        assert!(!validate_lei_checksum("5493001KJTIIGC8Y1R99"));
        assert!(!validate_lei_checksum("SHORT"));
        assert!(!validate_lei_checksum("5493001KJTIIGC8Y1R1A"));
    }

    #[test]
    fn batch_find_invalid_returns_bad_indices() {
        let leis = vec![
            "5493001KJTIIGC8Y1R12".to_string(),
            "BAD".to_string(),
            "5493001KJTIIGC8Y1R99".to_string(),
        ];
        assert_eq!(batch_find_invalid_leis(leis), vec![1, 2]);
    }
}
