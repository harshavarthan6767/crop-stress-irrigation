#!/usr/bin/env python
"""
IoT Sensor Simulator for Crop Stress Monitoring System
Generates realistic sensor readings and publishes via MQTT
"""

import json
import random
import time
import argparse
import paho.mqtt.client as mqtt
from datetime import datetime
from typing import Dict, List
import sys
import signal


class SensorSimulator:
    """Simulates realistic IoT sensor readings for crop monitoring"""

    def __init__(self, mqtt_broker: str, mqtt_port: int = 1883):
        self.mqtt_client = mqtt.Client(client_id=f"crop-stress-simulator-{int(time.time())}")
        self.mqtt_broker = mqtt_broker
        self.mqtt_port = mqtt_port
        self.running = True
        self.zones = self._init_zones()

        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        print(f"\n[SHUTDOWN] Received signal {signum}")
        self.running = False

    def connect(self):
        """Connect to MQTT broker"""
        try:
            self.mqtt_client.connect(self.mqtt_broker, self.mqtt_port, 60)
            self.mqtt_client.loop_start()
            print(f"✓ Connected to MQTT broker at {self.mqtt_broker}:{self.mqtt_port}")
            return True
        except Exception as e:
            print(f"✗ Failed to connect to MQTT broker: {e}")
            return False

    def disconnect(self):
        """Disconnect from MQTT broker"""
        if self.mqtt_client:
            self.mqtt_client.loop_stop()
            self.mqtt_client.disconnect()
            print("✓ Disconnected from MQTT broker")

    def _init_zones(self) -> List[Dict]:
        """Initialize farm zones with realistic configurations"""
        crops = [
            {"type": "corn", "stages": ["sprouting", "vegetative", "reproductive", "maturity"]},
            {"type": "wheat", "stages": ["germination", "tillering", "jointing", "heading", "ripening"]},
            {"type": "soybean", "stages": ["vegetative", "reproductive", "seed_fill"]},
            {"type": "tomato", "stages": ["seedling", "vegetative", "flowering", "fruiting"]},
        ]

        zones = []
        for i in range(1, 11):
            crop = random.choice(crops)
            current_stage = random.choice(crop["stages"])

            # Base parameters vary by crop type
            base_moisture = self._get_base_moisture(crop["type"])
            base_temp = self._get_base_temperature(crop["type"])

            zones.append({
                "zone_id": f"zone{i:02d}",
                "farm_id": f"farm{random.randint(1, 3):02d}",
                "crop_type": crop["type"],
                "growth_stage": current_stage,
                "latitude": 40.7128 + random.uniform(-0.1, 0.1),
                "longitude": -74.0060 + random.uniform(-0.1, 0.1),
                "area_sqm": random.randint(500, 2000),
                "base_moisture": base_moisture,
                "base_temp": base_temp,
                # Trend parameters (simulate gradual changes)
                "moisture_trend": random.uniform(-0.001, 0.001),
                "temp_trend": random.uniform(-0.1, 0.1),
            })

        return zones

    def _get_base_moisture(self, crop_type: str) -> float:
        """Get base soil moisture range by crop type"""
        ranges = {
            "corn": (0.25, 0.40),
            "wheat": (0.20, 0.35),
            "soybean": (0.30, 0.45),
            "tomato": (0.35, 0.50),
        }
        min_val, max_val = ranges.get(crop_type, (0.25, 0.40))
        return random.uniform(min_val, max_val)

    def _get_base_temperature(self, crop_type: str) -> float:
        """Get base temperature range by crop type"""
        ranges = {
            "corn": (22, 32),
            "wheat": (15, 25),
            "soybean": (20, 30),
            "tomato": (18, 28),
        }
        min_temp, max_temp = ranges.get(crop_type, (20, 30))
        return random.uniform(min_temp, max_temp)

    def _generate_readings(self, zone: Dict) -> Dict:
        """Generate realistic sensor readings for a zone"""

        # Update trends (simulates natural progression)
        zone["moisture_trend"] += random.uniform(-0.0005, 0.0005)
        zone["moisture_trend"] = max(-0.005, min(0.005, zone["moisture_trend"]))

        zone["temp_trend"] += random.uniform(-0.05, 0.05)
        zone["temp_trend"] = max(-1.0, min(1.0, zone["temp_trend"]))

        # Simulate daily cycle (higher temps during day)
        hour = datetime.now().hour
        daily_temp_variation = 3 * (1 if 6 <= hour <= 18 else -1)

        # Simulate occasional irrigation events
        if random.random() < 0.05:  # 5% chance of recent irrigation
            zone["moisture_trend"] = 0.01  # Rapid increase after irrigation

        # Generate readings with noise
        soil_moisture_vwc = max(0.1, min(0.6,
            zone["base_moisture"] + zone["moisture_trend"] * 100 + random.uniform(-0.05, 0.05)
        ))

        air_temperature_celsius = zone["base_temp"] + zone["temp_trend"] * 10 + daily_temp_variation + random.uniform(-2, 2)

        relative_humidity_percent = max(20, min(90,
            50 + 20 * abs(zone["temp_trend"]) + random.uniform(-10, 10)
        ))

        # Simulate sensor values that are often correlated
        if soil_moisture_vwc < 0.25:  # Dry soil -> higher temp, lower humidity
            air_temperature_celsius += 2
            relative_humidity_percent -= 10

        # Convert to raw sensor readings
        air_temperature_fahrenheit = (air_temperature_celsius * 9/5) + 32
        soil_temp_raw = air_temperature_celsius + random.uniform(-1, 1)

        readings = {
            "sensor_id": f"sensor-{zone['zone_id']}",
            "zone_id": zone["zone_id"],
            "farm_id": zone["farm_id"],
            "timestamp": datetime.now().isoformat(),
            "readings": {
                "soil_moisture_vwc": round(soil_moisture_vwc, 3),
                "air_temperature_celsius": round(air_temperature_celsius, 2),
                "air_temperature_fahrenheit": round(air_temperature_fahrenheit, 1),
                "relative_humidity_percent": round(relative_humidity_percent, 1),
                "soil_temperature_celsius": round(soil_temp_raw, 2),
                "solar_radiation_wm2": round(random.uniform(100, 800), 1),
                "wind_speed_ms": round(random.uniform(0, 8), 2),
                "barometric_pressure_kpa": round(random.uniform(98, 103), 2),
                "vapor_pressure_deficit_kpa": round(random.uniform(0, 3), 3),
                "battery_voltage": round(random.uniform(3.0, 4.2), 2),
                "signal_strength_dbm": round(random.uniform(-90, -50), 0),
            },
            "metadata": {
                "crop_type": zone["crop_type"],
                "growth_stage": zone["growth_stage"],
            }
        }

        return readings

    def _get_stress_level(self, readings: Dict) -> tuple[str, float]:
        """Calculate realistic stress level from sensor readings"""

        moisture = readings["readings"]["soil_moisture_vwc"]
        temp = readings["readings"]["air_temperature_celsius"]
        humidity = readings["readings"]["relative_humidity_percent"]

        # Calculate Crop Water Stress Index (CWSI) approximation
        # Lower moisture, higher temp, lower humidity = higher stress

        moisture_stress = max(0, (0.35 - moisture) / 0.35)  # Normalize to 0-1
        temp_stress = max(0, (temp - 30) / 10)
        humidity_stress = max(0, (40 - humidity) / 40)

        # Combined stress index (0-1)
        stress_index = (moisture_stress * 0.6 + temp_stress * 0.3 + humidity_stress * 0.1)

        # Determine stress level and confidence
        if stress_index >= 0.7:
            level = "high_stress"
            confidence = min(1.0, stress_index)
        elif stress_index >= 0.3:
            level = "moderate_stress"
            confidence = abs(stress_index - 0.5) * 2
        else:
            level = "healthy"
            confidence = 1 - stress_index

        # Add more uncertainty during transitions
        if 0.25 < stress_index < 0.75:
            confidence *= 0.8

        confidence = max(0.5, min(1.0, confidence))

        return level, round(confidence, 2)

    def publish_readings(self, zone: Dict) -> bool:
        """Publish sensor readings to MQTT"""

        readings = self._generate_readings(zone)
        stress_level, confidence = self._get_stress_level(readings)

        # Add stress prediction to readings
        readings["stress_prediction"] = {
            "stress_level": stress_level,
            "confidence": confidence,
            "model_version": "simulation-v1"
        }

        topic = f"sensors/{zone['zone_id']}"
        payload = json.dumps(readings, indent=2)

        try:
            result = self.mqtt_client.publish(topic, payload, qos=1)
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] 📡 {zone['zone_id']} → {stress_level:15s} "
                      f"(confidence: {confidence:3.0%}, moisture: {readings['readings']['soil_moisture_vwc']:5.1%})"
                )
                return True
            else:
                print(f"✗ Failed to publish to {topic}: {result.rc}")
                return False
        except Exception as e:
            print(f"✗ Exception publishing to {topic}: {e}")
            return False

    def run(self, interval: int = 5):
        """Run the simulator"""

        if not self.connect():
            return

        print(f"🌾 Starting Crop Stress Monitoring Sensor Simulator")
        print(f"🚜 Simulating {len(self.zones)} zones across multiple farms")
        print(f"MQTT Broker: {self.mqtt_broker}:{self.mqtt_port}")
        print(f"Publishing interval: {interval}s")
        print(f"Press Ctrl+C to stop\n")

        iteration = 0
        while self.running:
            try:
                # Shuffle zones for natural randomness
                random.shuffle(self.zones)

                # Publish readings for each zone
                for zone in self.zones:
                    self.publish_readings(zone)
                    time.sleep(0.1)  # Small delay between zone readings

                iteration += 1

                # Print statistics every 10 iterations
                if iteration % 10 == 0:
                    print(f"\n{'='*60}")
                    print(f"📊 Iteration {iteration} completed")
                    print(f"{'='*60}\n")

                # Wait before next cycle
                time.sleep(max(0, interval - len(self.zones) * 0.1))

            except KeyboardInterrupt:
                print("\n[SHUTDOWN] Stopping simulator...")
                break
            except Exception as e:
                print(f"\n[ERROR] Exception in main loop: {e}")
                time.sleep(5)

        self.disconnect()
        print("✓ Simulator stopped")


def main():
    parser = argparse.ArgumentParser(
        description="Crop Stress Monitoring - Sensor Simulator",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument(
        "--broker",
        type=str,
        default="localhost",
        help="MQTT broker hostname (default: localhost)"
    )

    parser.add_argument(
        "--port",
        type=int,
        default=1883,
        help="MQTT broker port (default: 1883)"
    )

    parser.add_argument(
        "--interval",
        type=int,
        default=5,
        help="Publishing interval in seconds (default: 5)"
    )

    parser.add_argument(
        "--zones",
        type=int,
        default=10,
        help="Number of zones to simulate (default: 10)"
    )

    args = parser.parse_args()

    simulator = SensorSimulator(args.broker, args.port)
    simulator.run(args.interval)


if __name__ == "__main__":
    main()