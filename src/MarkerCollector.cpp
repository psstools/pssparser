/*
 * MarkerCollector.cpp
 *
 *  Created on: Oct 10, 2020
 *      Author: ballance
 */

#include "Marker.h"
#include "MarkerCollector.h"
#include "lint/catalog/Catalog.h"

namespace pssp {



MarkerCollector::MarkerCollector() {
	for (uint32_t i=0; i<static_cast<uint32_t>(MarkerSeverityE::NumLevels); i++) {
		m_count[i] = 0;
	}
}

MarkerCollector::~MarkerCollector() {
	// TODO Auto-generated destructor stub
}

void MarkerCollector::marker(const IMarker *m) {
	if (m_stopped) {
		// Cap already announced via PSSP007; drop everything further so a
		// hopelessly-broken file cannot flood the caller with cascades.
		return;
	}

	// A demoted error (setSeverityOverride) is a warning from here on: it is
	// not counted against the cap, and it does not stop the build.
	IMarkerUP c(m->clone());
	if (c->id().empty()) {
		// A core marker whose code its emitter did not set: the catalogue's
		// message patterns give it (lint-core-plan.md C7.3), so every host --
		// the WASM build too -- sees the code the CLI reports.
		c->setId(lint::catalog::codeFor(c->msg()));
	}
	if (!m_sev_override.empty()) {
		auto it = m_sev_override.find(c->id());
		if (it != m_sev_override.end()) {
			c->setSeverity(it->second);
		}
	}

	if (m_max_errors > 0 && c->severity() == MarkerSeverityE::Error) {
		m_error_count++;
		if (m_error_count > m_max_errors) {
			Marker cap(
					"too many errors (" + std::to_string(m_max_errors) +
					"); stopped reporting further errors for this file",
					MarkerSeverityE::Error,
					m->loc(),
					"PSSP007");
			m_markers.push_back(IMarkerUP(cap.clone()));
			m_count[static_cast<uint32_t>(MarkerSeverityE::Error)]++;
			m_stopped = true;
			return;
		}
	}

	MarkerSeverityE sev = c->severity();
	m_markers.push_back(std::move(c));
	m_count[static_cast<uint32_t>(sev)]++;
}

const std::vector<std::string> &MarkerCollector::demotable() {
	// The compatibility forms the grammar accepts: PSS151, the last item of
	// a block with no ';'; PSS155, C's do-while; PSS156, ';' before 'else'.
	// And the link-level ones: PSS153, a label inside a replicate with no
	// label array; PSS157, an action and a function of one name; PSS158, a
	// repeated import; PSS159, 'extend component pss_top' with none declared;
	// PSS160, 'const X = X' with an outer X; PSS161, a constraint named like
	// a field; PSS162, an override leaving out defaulted parameters.
	static const std::vector<std::string> codes = {
		"PSS151", "PSS153", "PSS155", "PSS156", "PSS157", "PSS158", "PSS159",
		"PSS160", "PSS161", "PSS162"};
	return codes;
}

bool MarkerCollector::isDemotable(const std::string &code) {
	for (const std::string &c : demotable()) {
		if (c == code) {
			return true;
		}
	}
	return false;
}

bool MarkerCollector::setSeverityOverride(const std::string &code, MarkerSeverityE sev) {
	if (!isDemotable(code) || sev == MarkerSeverityE::Error) {
		return false;
	}
	m_sev_override[code] = sev;
	return true;
}

bool MarkerCollector::hasSeverity(MarkerSeverityE s) {
	return m_count[static_cast<uint32_t>(s)];
}

}
