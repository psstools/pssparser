/****************************************************************************
 * ConstraintRecovery.h -- keeps error recovery inside a constraint block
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
#pragma once

class PSSParser;

namespace pssp {

/**
 * Give `parser` the prediction that keeps a bad constraint item's error
 * inside the item.
 *
 * `constraint_block` ends in `last=unterminated_constraint_item?` (PSS151),
 * so its item loop no longer decides on one token: an item and `last` both
 * start with an expression. When the next item is wrong (`a = -b;`) neither
 * fits, the loop decision fails, and recovery used to leave the block --
 * every later item became an error of the enclosing struct. The loop was
 * LL(1) before, and took any token that can start an item as an item; with
 * this, a failed prediction at that one decision does the same, so the item
 * reports the error and recovers inside the block, as it did.
 *
 * Call after `setProfile()`, which replaces the simulator: under profiling
 * this one derives from ProfilingATNSimulator, so the profile is of the same
 * parse.
 */
void installConstraintRecovery(PSSParser &parser);

}
