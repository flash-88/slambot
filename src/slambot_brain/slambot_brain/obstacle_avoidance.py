import math
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
from geometry_msgs.msg import Twist

class BrainNodeV7(Node):
    def __init__(self):
        super().__init__('slambot_brain')
        self.publisher_ = self.create_publisher(Twist, '/cmd_vel', 10)
        self.subscription = self.create_subscription(LaserScan, '/scan', self.scan_callback, 10)
        self.get_logger().info('SLAMbot V7 Online! Path-Choosing & Dead-End Escape.')
        
        self.panic_counter = 0
        self.turning_direction = 0.0

    def scan_callback(self, msg):
        if not msg.ranges or not math.isfinite(msg.angle_min) or not math.isfinite(msg.angle_increment) or msg.angle_increment == 0.0:
            return

        range_min = max(msg.range_min, 0.0) if math.isfinite(msg.range_min) else 0.0
        range_max = msg.range_max if (math.isfinite(msg.range_max) and msg.range_max > 0.0) else 10.0

        # 1. DEFINE THE VISION CONES (angle-based, normalized to [-pi, pi])
        front_left = []
        front_right = []
        far_left = []   # Checking the left hallway
        far_right = []  # Checking the right hallway
        rear = []       # Checking rear clearance for safe panic recovery

        quarter_pi = math.pi / 4.0
        half_pi = math.pi / 2.0
        three_quarter_pi = 3.0 * math.pi / 4.0

        for i, r in enumerate(msg.ranges):
            if not math.isfinite(r) or not (range_min < r < range_max):
                continue
            raw_angle = msg.angle_min + i * msg.angle_increment
            angle = math.atan2(math.sin(raw_angle), math.cos(raw_angle))

            if 0.0 <= angle < quarter_pi:
                front_left.append(r)
            elif -quarter_pi <= angle < 0.0:
                front_right.append(r)
            elif quarter_pi <= angle < half_pi:
                far_left.append(r)
            elif -half_pi <= angle < -quarter_pi:
                far_right.append(r)
            elif abs(angle) >= three_quarter_pi:
                rear.append(r)

        def get_min(ray_array):
            return min(ray_array) if ray_array else 5.0

        min_fl = get_min(front_left)
        min_fr = get_min(front_right)
        min_front = min(min_fl, min_fr)

        min_far_l = get_min(far_left)
        min_far_r = get_min(far_right)
        min_rear = get_min(rear)

        twist = Twist()

        # 2. PHYSICAL TRAP PANIC (Just in case it actually bumps a wall)
        if self.panic_counter > 0:
            if min_rear < 0.35:
                twist.linear.x = 0.0
            else:
                twist.linear.x = -0.25
            twist.angular.z = 1.0
            self.panic_counter -= 1
            self.publisher_.publish(twist)
            return

        if min_front < 0.25: 
            self.get_logger().warn('TOO CLOSE! Reversing.')
            self.panic_counter = 15 
            self.turning_direction = 0.0 
            twist.linear.x = 0.0
            twist.angular.z = 0.0
            
        # 3. AVOIDANCE & PATH CHOOSING ZONE
        elif min_front < 0.65:
            twist.linear.x = 0.0 # Hit the brakes!
            
            # If we haven't picked a direction yet, analyze the room!
            if self.turning_direction == 0.0:
                
                # Calculate which side has more open space
                left_clearance = min_fl + min_far_l
                right_clearance = min_fr + min_far_r
                
                # DEAD END PROTOCOL: Nowhere to go!
                if min_far_l < 0.5 and min_far_r < 0.5:
                    self.get_logger().warn('DEAD END DETECTED! Executing U-Turn.')
                    self.turning_direction = 1.2 # Fast spin to turn back
                
                # PATH CHOOSING: Left is more open
                elif left_clearance > right_clearance:
                    self.get_logger().info('Left path is clearer. Turning Left.')
                    self.turning_direction = 0.6 
                
                # PATH CHOOSING: Right is more open
                else:
                    self.get_logger().info('Right path is clearer. Turning Right.')
                    self.turning_direction = -0.6
                    
            # Execute the committed turn
            twist.angular.z = self.turning_direction
                
        # 4. CRUISE ZONE
        else:
            self.turning_direction = 0.0 # Path clear! Erase memory.
            twist.linear.x = 0.35 
            twist.angular.z = 0.0

        self.publisher_.publish(twist)

def main(args=None):
    rclpy.init(args=args)
    node = BrainNodeV7()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

if __name__ == '__main__':
    main()
