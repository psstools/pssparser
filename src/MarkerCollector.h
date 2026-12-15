/*
 * MarkerCollector.h
 *
 *  Created on: Oct 10, 2020
 *      Author: ballance
 */

#pragma once
#include <map>
#include <string>
#include <vector>
#include "pssp/IMarkerCollector.h"

namespace pssp {



class MarkerCollector : public virtual IMarkerCollector {
public:
	MarkerCollector();

	virtual ~MarkerCollector();

	virtual void marker(const IMarker *m) override;

	virtual bool hasSeverity(MarkerSeverityE s) override;

	const std::vector<IMarkerUP> &markers() const {
		return m_markers;
	}

	virtual void setMaxErrors(int32_t max) override {
		m_max_errors = max;
	}

	virtual bool maxErrorsExceeded() const override {
		return m_stopped;
	}

	virtual bool setSeverityOverride(const std::string &code, MarkerSeverityE sev) override;

	virtual const std::vector<std::string> &demotableCodes() const override {
		return demotable();
	}

	/** Errors a host may demote: each is a construct pssparser accepts
	 * outside the LRM and builds as if it were written correctly, so the
	 * build is sound when the marker is not an error. Add a code only with
	 * that property; nothing else checks it. */
	static const std::vector<std::string> &demotable();

	static bool isDemotable(const std::string &code);

private:
	uint32_t					m_count[static_cast<uint32_t>(MarkerSeverityE::NumLevels)];
	std::vector<IMarkerUP>		m_markers;
	int32_t						m_max_errors = 0; // 0 = unlimited
	int32_t						m_error_count = 0;
	bool						m_stopped = false;
	std::map<std::string, MarkerSeverityE>	m_sev_override;


};

}
