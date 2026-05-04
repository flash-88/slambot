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
        # 1. DEFINE THE VISION CONES
        front_left = msg.ranges[180:225]
        front_right = msg.ranges[135:180]
        far_left = msg.ranges[225:270]   # Checking the left hallway
        far_right = msg.ranges[90:135]   # Checking the right hallway
        
        def get_min(ray_array):
            valid = [r for r in ray_array if r != float('inf') and r > 0.0]
            return min(valid) if len(valid) > 0 else 5.0

        min_fl = get_min(front_left)
        min_fr = get_min(front_right)
        min_front = min(min_fl, min_fr)

        min_far_l = get_min(far_left)
        min_far_r = get_min(far_right)

        twist = Twist()

        # 2. PHYSICAL TRAP PANIC (Just in case it actually bumps a wall)
        if self.panic_counter > 0:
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
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
