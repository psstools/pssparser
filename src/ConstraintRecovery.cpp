/****************************************************************************
 * ConstraintRecovery.cpp -- keeps error recovery inside a constraint block
 *
 * Copyright 2026 Matthew Ballance and Contributors
 *
 * Licensed under the Apache License, Version 2.0 (the "License"); you may
 * not use this file except in compliance with the License.
 * You may obtain a copy of the License at:
 *
 *   http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 ****************************************************************************/
#include <utility>
#include "antlr4-runtime.h"
#include "atn/ProfilingATNSimulator.h"
#include "PSSParser.h"
#include "ConstraintRecovery.h"

namespace pssp {

namespace {

/** `Base`'s prediction, except at the constraint_block item loop: there a
 * prediction that fails on a token that can start an item enters the loop
 * (alternative 1 of a greedy `*` loop). Every other decision, and every
 * prediction that succeeds, is `Base`'s own. */
template <class Base> class ConstraintRecovery : public Base {
public:
    template <class... Args> ConstraintRecovery(
            size_t decision,
            const antlr4::misc::IntervalSet &first,
            Args&&... args) :
            Base(std::forward<Args>(args)...),
            m_decision(decision), m_first(first) { }

    size_t adaptivePredict(
            antlr4::TokenStream *input,
            size_t decision,
            antlr4::ParserRuleContext *outerContext) override {
        if (decision != m_decision) {
            return Base::adaptivePredict(input, decision, outerContext);
        }
        try {
            return Base::adaptivePredict(input, decision, outerContext);
        } catch (antlr4::NoViableAltException &) {
            // adaptivePredict leaves the input where it found it.
            if (m_first.contains(input->LA(1))) {
                return 1;
            }
            throw;
        }
    }

private:
    size_t                          m_decision;
    antlr4::misc::IntervalSet       m_first;
};

/** The decision of constraint_block's item loop: its one star-loop entry. */
size_t itemLoopDecision(const antlr4::atn::ATN &atn) {
    size_t found = antlr4::atn::ATN::INVALID_ALT_NUMBER;
    for (size_t d=0; d<atn.decisionToState.size(); d++) {
        antlr4::atn::DecisionState *s = atn.decisionToState[d];
        if (s->ruleIndex == PSSParser::RuleConstraint_block
                && s->getStateType() == antlr4::atn::ATNStateType::STAR_LOOP_ENTRY) {
            found = d;
            break;
        }
    }
    return found;
}

}

void installConstraintRecovery(PSSParser &parser) {
    const antlr4::atn::ATN &atn = parser.getATN();
    size_t decision = itemLoopDecision(atn);
    if (decision == antlr4::atn::ATN::INVALID_ALT_NUMBER) {
        return; // The grammar changed shape; prediction is then ANTLR's own.
    }
    const antlr4::misc::IntervalSet &first = atn.nextTokens(
        atn.ruleToStartState[PSSParser::RuleConstraint_body_item]);

    antlr4::atn::ParserATNSimulator *cur =
        parser.getInterpreter<antlr4::atn::ParserATNSimulator>();
    antlr4::atn::PredictionMode mode = cur->getPredictionMode();
    antlr4::atn::ParserATNSimulator *sim;
    if (dynamic_cast<antlr4::atn::ProfilingATNSimulator *>(cur)) {
        sim = new ConstraintRecovery<antlr4::atn::ProfilingATNSimulator>(
            decision, first, &parser);
    } else {
        sim = new ConstraintRecovery<antlr4::atn::ParserATNSimulator>(
            decision, first, &parser, atn, cur->decisionToDFA,
            cur->getSharedContextCache());
    }
    // Deletes `cur`; the DFA and context cache are the grammar's static data.
    parser.setInterpreter(sim);
    sim->setPredictionMode(mode);
}

}
