"""Internal allowlisted tool contracts. No callable execution or network access."""
from backend.contracts import models as m
# name, input DTO, output DTO, modes, timeout seconds, policy
TOOLS = [
 ('search_education_documents',m.EducationSearch,m.EvidenceList,['education'],5,'approved active index only; server citation IDs'),
 ('search_emergency_guidelines',m.EmergencyProtocolQuery,m.ProtocolReference,['emergency'],1,'internal deterministic selector only; never return raw protocol to model'),
 ('get_current_location',m.Empty,m.LocationAction,['live','emergency'],1,'user-mediated UI only; no sensor access; no queue/log raw coordinates'),
 ('find_nearby_aed',m.ToolLocationSearch,m.LiveAED,['live','emergency'],3,'coordinates injected by trusted app context after consent; emergency UI not blocked'),
 ('find_nearby_shelters',m.ToolShelterSearch,m.LiveShelter,['live','emergency'],3,'consented app context; facility suitability/availability unknown explicitly'),
 ('get_disaster_alerts',m.ToolRegion,m.LiveDisaster,['live','emergency'],3,'region only; stale/unavailable distinct'),
 ('get_air_quality',m.AirQuery,m.AirQuality,['live'],3,'measurement and alert independent'),
 ('get_infection_information',m.ToolInfection,m.LiveInfection,['live'],3,'official priority; no diagnosis'),
 ('get_learning_content',m.ToolContentQuery,m.ContentList,['education'],3,'published versions only'),
 ('get_simulation_scenario',m.ScenarioQuery,m.SimulationSummary,['education','simulation'],3,'published only; no correct choices'),
 ('get_card_news',m.CardDate,m.CardList,['education','live'],3,'published max 3 for KST date'),
 ('request_emergency_call_screen',m.CallScreenIn,m.CallScreenAction,['emergency'],1,'deterministic action allowlist; Android user taps ACTION_DIAL; no automatic calls'),
]
