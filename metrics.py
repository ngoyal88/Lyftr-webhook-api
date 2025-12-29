from collections import defaultdict
from typing import Dict, List
import threading


class Counter:
    """Simple counter metric"""
    def __init__(self, name: str, help_text: str):
        self.name = name
        self.help_text = help_text
        self.values: Dict[tuple, float] = defaultdict(float)
        self.lock = threading.Lock()
    
    def inc(self, labels: Dict[str, str], value: float = 1.0):
        """Increment counter"""
        with self.lock:
            label_key = tuple(sorted(labels.items()))
            self.values[label_key] += value
    
    def export(self) -> str:
        """Export in Prometheus format"""
        lines = [f"# HELP {self.name} {self.help_text}"]
        lines.append(f"# TYPE {self.name} counter")
        
        with self.lock:
            for label_items, value in sorted(self.values.items()):
                if label_items:
                    labels_str = ",".join([f'{k}="{v}"' for k, v in label_items])
                    lines.append(f"{self.name}{{{labels_str}}} {value}")
                else:
                    lines.append(f"{self.name} {value}")
        
        return "\n".join(lines)


class Histogram:
    """Simple histogram metric"""
    def __init__(self, name: str, help_text: str, buckets: List[float]):
        self.name = name
        self.help_text = help_text
        self.buckets = sorted(buckets) + [float('inf')]
        self.counts = defaultdict(lambda: [0] * len(self.buckets))
        self.sums = defaultdict(float)
        self.lock = threading.Lock()
    
    def observe(self, value: float, labels: Dict[str, str] = None):
        """Observe a value"""
        labels = labels or {}
        label_key = tuple(sorted(labels.items()))
        
        with self.lock:
            for i, bucket in enumerate(self.buckets):
                if value <= bucket:
                    self.counts[label_key][i] += 1
            self.sums[label_key] += value
    
    def export(self) -> str:
        """Export in Prometheus format"""
        lines = [f"# HELP {self.name} {self.help_text}"]
        lines.append(f"# TYPE {self.name} histogram")
        
        with self.lock:
            for label_items, counts in sorted(self.counts.items()):
                label_str = ""
                if label_items:
                    label_str = ",".join([f'{k}="{v}"' for k, v in label_items])
                    label_str = "{" + label_str + ","
                else:
                    label_str = "{"
                
                for i, bucket in enumerate(self.buckets):
                    bucket_label = "+Inf" if bucket == float('inf') else str(bucket)
                    lines.append(f'{self.name}_bucket{{{label_str}le="{bucket_label}"}} {counts[i]}')
                
                total_count = counts[-1] if counts else 0
                total_sum = self.sums.get(label_items, 0)
                
                labels_only = "{" + ",".join([f'{k}="{v}"' for k, v in label_items]) + "}" if label_items else ""
                lines.append(f"{self.name}_sum{labels_only} {total_sum}")
                lines.append(f"{self.name}_count{labels_only} {total_count}")
        
        return "\n".join(lines)


class MetricsRegistry:
    """Registry for all metrics"""
    def __init__(self):
        self.metrics = {}
        self.lock = threading.Lock()
        
        # Register default metrics
        self.register_counter(
            "http_requests_total",
            "Total HTTP requests by path and status"
        )
        self.register_counter(
            "webhook_requests_total",
            "Total webhook requests by result"
        )
        self.register_histogram(
            "request_latency_ms",
            "Request latency in milliseconds",
            [100, 250, 500, 1000, 2500, 5000]
        )
    
    def register_counter(self, name: str, help_text: str):
        """Register a counter"""
        with self.lock:
            if name not in self.metrics:
                self.metrics[name] = Counter(name, help_text)
    
    def register_histogram(self, name: str, help_text: str, buckets: List[float]):
        """Register a histogram"""
        with self.lock:
            if name not in self.metrics:
                self.metrics[name] = Histogram(name, help_text, buckets)
    
    def get_counter(self, name: str) -> Counter:
        """Get counter by name"""
        return self.metrics.get(name)
    
    def get_histogram(self, name: str) -> Histogram:
        """Get histogram by name"""
        return self.metrics.get(name)
    
    def export(self) -> str:
        """Export all metrics in Prometheus format"""
        lines = []
        with self.lock:
            for metric in self.metrics.values():
                lines.append(metric.export())
                lines.append("")  # Empty line between metrics
        
        return "\n".join(lines)


# Global registry
metrics_registry = MetricsRegistry()


def increment_counter(name: str, labels: Dict[str, str], value: float = 1.0):
    """Increment a counter"""
    counter = metrics_registry.get_counter(name)
    if counter:
        counter.inc(labels, value)


def observe_latency(latency_ms: float, labels: Dict[str, str] = None):
    """Observe request latency"""
    histogram = metrics_registry.get_histogram("request_latency_ms")
    if histogram:
        histogram.observe(latency_ms, labels or {})