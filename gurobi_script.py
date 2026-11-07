import gurobipy as gp
from gurobipy import GRB
import numpy as np
import scipy.sparse as sp	



################### Generate Random Traffic matrix ################

import numpy as np

def generate_random_traffic_matrix():
    n = 8
    max_volume = 4.0
    
    # 1. Generate an 8x8 matrix of random non-negative real numbers
    # T in R_>=0^(8x8)
    T_raw = np.random.rand(n, n)
    
    # 2. Enforce T_ii = 0 for all i (no self-traffic)
    np.fill_diagonal(T_raw, 0.0)
    
    # 3. Find the current highest row sum and column sum
    max_row_sum = np.max(np.sum(T_raw, axis=1))
    max_col_sum = np.max(np.sum(T_raw, axis=0))
    
    # 4. Find the absolute bottleneck (the largest sum across both rows and columns)
    bottleneck = max(max_row_sum, max_col_sum)
    
    # 5. Scale the entire matrix so the bottleneck sum becomes exactly 4.0
    # This guarantees that all sum(T_ij) for rows and columns are <= 4
    T_scaled = T_raw * (max_volume / bottleneck)
    
    # 6. Convert to a Python dictionary mapped by (source, destination) tuples 
    # so it plugs directly into your existing Gurobi flow conservation constraints
    T_dict = {}
    for i in range(n):
        for j in range(n):
            T_dict[i, j] = T_scaled[i, j]
            
    return T_dict


def run(T):






    model = gp.Model("8x8_Topology")


    nodes = range(8)

    ###################### VARIABLES ######################

    #done using the gurobi's "tupledict" structure

    # 1. Topology variables (x_ij)
    # Domain: {0, 1} | Count: 8 x 7 = 56
    # We use a generator to skip i == j (self-loops)
    x = model.addVars(
        ((i, j) for i in nodes for j in nodes if i != j),
        vtype=GRB.BINARY,
        name="x"
    )

    # 2. Flow variables (f^s_ij)
    # Domain: >= 0, continuous | Count: 8 x 56 = 448
    # Indexed by source 's', and link 'i' -> 'j' (where i != j)
    f = model.addVars(
        ((s, i, j) for s in nodes for i in nodes for j in nodes if i != j),
        lb=0.0,
        vtype=GRB.CONTINUOUS, 
        name="f"
    )

    # 3. Concurrent-flow scale (theta)
    # Domain: >= 0, continuous | Count: 1
    theta = model.addVar(
        lb=0.0,
        vtype=GRB.CONTINUOUS,
        name="theta"
    )



    ###################### Constraints ######################


    for i in nodes:
        #out degree
        #for each node, sum the outgoing nodes (done with * as wildcard encounts all other nodes)
        model.addConstr(x.sum(i, '*') == 4, name=f"out_degree_{i}")

        #similar to above but in degree
        model.addConstr(x.sum('*', i) == 4, name=f"in_degree_{i}")



        #Flow conservation
        s = i
        for v in nodes:
            # f.sum(s, v, '*') automatically sums over all w != v 
            # f.sum(s, '*', v) automatically sums over all u != v
            net_flow_leaving = f.sum(s, v, '*') - f.sum(s, '*', v)
            
            if v == s:
                total_demand = sum(T[s, j] for j in nodes if j != s)
                model.addConstr(net_flow_leaving == theta * total_demand, name=f"flow_cons_src_{s}_{v}")
            else:
                model.addConstr(net_flow_leaving == -theta * T[s, v], name=f"flow_cons_dest_{s}_{v}")

        #Capacity
        for j in nodes:
            if i != j:
                # x_ij = 0 closes the link, and x_ij = 1 opens it with capacity 1, acting as both capacity and topology[cite: 5]
                model.addConstr(f.sum('*', i, j) <= x[i, j], name=f"cap_{i}_{j}")

        #domains are set in the variable section

    ######################### RUN MODEL #########################

    model.update()
    model.setObjective(theta, GRB.MAXIMIZE)
    model.optimize()



    if model.status == GRB.OPTIMAL:
        print(f"\n --------------------------------------------------------")
        print(f"\nOptimal Concurrent Flow Scale (theta): {theta.X:.4f}")
        
        print("\nOptimal Topology (Edges to build):")
        for i in nodes:
            for j in nodes:
                if i != j:
                    # If the binary variable x_ij is 1 (allowing for floating point tolerance)
                    if x[i, j].X > 0.5:
                        print(f"Link {i} -> {j}")
    else:
        print("\nNo optimal solution found. Model status:", model.status)



def generate_uniform_traffic_matrix():
    n = 8
    max_volume = 4.0
    
    # Calculate the uniform demand for each pair: d / (n - 1)
    uniform_demand = max_volume / (n - 1)
    
    # 1. Generate an 8x8 matrix filled entirely with the uniform demand
    T_scaled = np.full((n, n), uniform_demand)
    
    # 2. Enforce T_ii = 0 for all i (no self-traffic)
    np.fill_diagonal(T_scaled, 0.0)
    
    # 3. Convert to a Python dictionary mapped by (source, destination) tuples
    T_dict = {}
    for i in range(n):
        for j in range(n):
            T_dict[i, j] = T_scaled[i, j]
            
    return T_dict

import numpy as np

def generate_ring_traffic_matrix():
    n = 8
    max_volume = 4.0
    
    # 1. Initialize an 8x8 matrix filled entirely with zeros
    T_scaled = np.zeros((n, n))
    
    # 2. Assign the maximum volume to the ring sequence
    # Node i sends exactly max_volume to Node (i + 1) modulo n
    for i in range(n):
        next_node = (i + 1) % n
        T_scaled[i, next_node] = max_volume
        
    # 3. Convert to a Python dictionary mapped by (source, destination) tuples
    T_dict = {}
    for i in range(n):
        for j in range(n):
            T_dict[i, j] = T_scaled[i, j]
            
    return T_dict


import numpy as np

def generate_permutation_traffic_matrix():
    n = 8
    max_volume = 4.0
    
    # 1. Generate a derangement (a permutation with no self-loops)
    while True:
        perm = np.random.permutation(n)
        # Check if any node maps to itself (i.e., if perm[i] == i)
        if not np.any(perm == np.arange(n)):
            break
            
    # 2. Initialize an 8x8 matrix filled entirely with zeros
    T_scaled = np.zeros((n, n))
    
    # 3. Assign the maximum volume to the specific target for each node
    for i in range(n):
        dest = perm[i]
        T_scaled[i, dest] = max_volume
        
    # 4. Convert to a Python dictionary mapped by (source, destination) tuples
    T_dict = {}
    for i in range(n):
        for j in range(n):
            T_dict[i, j] = T_scaled[i, j]
            
    return T_dict

# Generate the random permutation matrix
T = generate_permutation_traffic_matrix()

# Generate the ring matrix
#T = generate_ring_traffic_matrix()

#generate random matrix
#T= generate_random_traffic_matrix()

# Generate the uniform matrix
#T = generate_uniform_traffic_matrix()

run(T)






