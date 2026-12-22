"""Deterministic analyst note for one explained alert.

The note only restates numbers already stored in the alert record and adds fixed reference text (what a feature
measures, what an attack family usually means, what to check first). No model output is generated here, and the
reference text is general guidance that has not been reviewed by a SOC analyst.
"""

NSL_FEATURES = {
    "duration": "connection length in seconds",
    "src_bytes": "bytes sent from source to destination",
    "dst_bytes": "bytes sent from destination to source",
    "land": "source and destination address and port are identical",
    "wrong_fragment": "number of wrong fragments",
    "urgent": "number of urgent packets",
    "hot": "number of 'hot' indicators in the connection content",
    "num_failed_logins": "failed login attempts",
    "logged_in": "whether a login succeeded",
    "num_compromised": "number of 'compromised' conditions",
    "root_shell": "whether a root shell was obtained",
    "su_attempted": "whether 'su root' was attempted",
    "num_root": "number of root accesses",
    "num_file_creations": "file creation operations",
    "num_shells": "shell prompts opened",
    "num_access_files": "operations on access control files",
    "num_outbound_cmds": "outbound commands in an FTP session",
    "is_host_login": "login belongs to the host list",
    "is_guest_login": "login is a guest login",
    "count": "connections to the same host in the past two seconds",
    "srv_count": "connections to the same service in the past two seconds",
    "serror_rate": "share of same-host connections with SYN errors",
    "srv_serror_rate": "share of same-service connections with SYN errors",
    "rerror_rate": "share of same-host connections with REJ errors",
    "srv_rerror_rate": "share of same-service connections with REJ errors",
    "same_srv_rate": "share of same-host connections to the same service",
    "diff_srv_rate": "share of same-host connections to different services",
    "srv_diff_host_rate": "share of same-service connections to different hosts",
    "dst_host_count": "recent connections to the same destination host",
    "dst_host_srv_count": "recent connections to the same destination host and service",
    "dst_host_same_srv_rate": "share of destination-host connections to the same service",
    "dst_host_diff_srv_rate": "share of destination-host connections to different services",
    "dst_host_same_src_port_rate": "share of destination-host connections from the same source port",
    "dst_host_srv_diff_host_rate": "share of destination-service connections from different hosts",
    "dst_host_serror_rate": "share of destination-host connections with SYN errors",
    "dst_host_srv_serror_rate": "share of destination-service connections with SYN errors",
    "dst_host_rerror_rate": "share of destination-host connections with REJ errors",
    "dst_host_srv_rerror_rate": "share of destination-service connections with REJ errors",
}
NSL_ONE_HOT = {"Protocol_type_": "transport protocol is", "service_": "destination service is",
               "flag_": "connection status flag is"}
CIC_FEATURES = {
    "Packet Length Std": "standard deviation of packet length in the flow",
    "Packet Length Variance": "variance of packet length in the flow",
    "Packet Length Mean": "mean packet length in the flow",
    "Max Packet Length": "largest packet in the flow",
    "Average Packet Size": "average packet size in the flow",
    "Total Length of Bwd Packets": "total bytes from destination to source",
    "Subflow Bwd Bytes": "average backward bytes per subflow",
    "Bwd Packet Length Mean": "mean packet length from destination to source",
    "Bwd Packet Length Max": "largest packet from destination to source",
    "Avg Bwd Segment Size": "average segment size from destination to source",
    "Total Length of Fwd Packets": "total bytes from source to destination",
    "Subflow Fwd Bytes": "average forward bytes per subflow",
    "Init_Win_bytes_forward": "initial TCP window size from source",
    "Init_Win_bytes_backward": "initial TCP window size from destination",
    "Destination Port": "destination port",
}
FEATURES = {"nsl-kdd": NSL_FEATURES, "cicids-2017": CIC_FEATURES}

_DOS = ("traffic that tries to exhaust a host or service",
        ["Compare the request or connection rate to the target with its normal baseline.",
         "Check whether the target service is degraded and how many sources are involved."])
_SCAN = ("reconnaissance of hosts, ports or services",
         ["List the ports and hosts contacted by the source in the same period.",
          "Check whether the source is an approved scanner, then look for follow-up connections."])
CLASSES = {
    "DoS": _DOS, "DoS/DDoS": _DOS, "Probe": _SCAN, "PortScan": _SCAN,
    "R2L": ("an attempt to gain local access from a remote machine",
            ["Review authentication logs of the destination for failed and then successful logins.",
             "Check the account used and any file transfer in the same session."]),
    "U2R": ("an attempt by a local user to gain administrator rights",
            ["Review privilege changes and root shells on the destination host.",
             "Check the integrity of access control files and newly created files."]),
    "Brute Force": ("repeated login attempts against a service",
                    ["Count failed logins per account and source on the destination service.",
                     "Check whether any attempt succeeded; if so, review that session."]),
    "Web Attack": ("an attack against a web application, such as brute force, XSS or SQL injection",
                   ["Review web server and WAF logs for the same source and time.",
                    "Inspect request parameters; flow features alone do not show the payload."]),
    "Bot": ("traffic of a host controlled by a botnet",
            ["Check the internal host for periodic connections to the same external address.",
             "Run an endpoint check on that host and look up the external address."]),
    "Infiltration": ("activity from inside the network after an initial compromise",
                     ["Review recent downloads and processes on the internal host.",
                      "Look for internal scanning or lateral connections from that host."]),
}
CAVEATS = [
    "Attributions describe model behaviour, not the cause of the traffic.",
    "Attack-family text and checks are general guidance, not validated by a SOC analyst.",
]


def describe_feature(dataset, name):
    known = FEATURES[dataset].get(name)
    if known:
        return known
    if dataset == "nsl-kdd":
        for prefix, text in NSL_ONE_HOT.items():
            if name.startswith(prefix):
                return f"{text} {name[len(prefix):]}"
    return "no description available"


def _evidence(dataset, items, effect):
    return [{"feature": item["feature"], "meaning": describe_feature(dataset, item["feature"]),
             "transformed_value": item["transformed_value"], "weight": item["weight"], "effect": effect(item["weight"])}
            for item in items if item["weight"]]


def analyst_note(alert, dataset, limit=3):
    """Build the note from one alert whose explanation status is 'explained'."""
    explanation = alert["explanation"]
    if explanation["status"] != "explained":
        raise ValueError("Analyst notes require an explained alert")
    ranked = sorted(alert["stage2_class_probabilities"].items(), key=lambda item: -item[1])
    name, top = ranked[0]
    if name != alert["predicted_attack_class"]:
        raise ValueError("Predicted class disagrees with the Stage 2 probabilities")
    meaning, checks = CLASSES.get(name, ("an attack family without reference text", []))
    assessment = f"The gate score {alert['stage1_attack_score']:.3f} reached the threshold {alert['stage1_threshold']:.3f}. "
    assessment += f"Stage 2 ranks {name} first ({top:.1%})"
    margin = None
    if len(ranked) > 1:
        margin = top - ranked[1][1]
        assessment += f", ahead of {ranked[1][0]} ({ranked[1][1]:.1%})"
    assessment += f". {name} means {meaning}."
    if alert["low_stage2_confidence"]:
        assessment += " The attack type is below the review cutoff; confirm it manually."
    return {
        "assessment": assessment,
        "stage2_margin_to_second_class": margin,
        "why_flagged": _evidence(dataset, explanation["stage1_tree_shap"]["top_features"][:limit],
                                 lambda w: "raises the Attack score" if w > 0 else "lowers the Attack score"),
        "why_this_type": _evidence(dataset, explanation["stage2_masks"]["top_features"][:limit],
                                   lambda _: "used by TabNet for this row (no direction)"),
        "suggested_checks": list(checks),
        "caveats": list(CAVEATS),
    }


def add_analyst_notes(alerts, dataset, count):
    for alert in alerts[:count]:
        alert["explanation"]["analyst_note"] = analyst_note(alert, dataset)
