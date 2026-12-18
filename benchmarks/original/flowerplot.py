import numpy as np
import pprint as pp

from queue import PriorityQueue

import itertools
import math
import concurrent.futures
import numpy as np
import random

# parse cli flags

import argparse
import time

START_TIME = time.time()
parser = argparse.ArgumentParser(description='Example script to demonstrate argparse.')
parser.add_argument('--debug', action='store_true', help='Enable debug mode')

# calculate how many around it are 0.3 and 0
# def count_values_around_cell(grid, i, j):
#     rows, cols = len(grid), len(grid[0])
#     count_0 = 0
#     count_0_3 = 0

#     for x in range(max(0, i - 1), min(rows, i + 2)):
#         for y in range(max(0, j - 1), min(cols, j + 2)):
#             if (x, y) != (i, j):
#                 if grid[x][y] == 0:
#                     count_0 += 1
#                 elif grid[x][y] == 0.2:
#                     count_0 += 0.5
#                 elif grid[x][y] == 0.3:
#                     count_0_3 += 1

#     print("count " + str(count_0))
#     if count_0_3 == 0:
#         return 0
#     else:
#         return count_0
    # return count_0, count_0_3

# print debug info for a flowerplot object
def print_debug(best_plot):
    best_plot.print_plot()
    print()
    best_plot.print_plot_debug()

def print_array(grid):
    column_widths = [max(len(str(grid[row][col])) for row in range(len(grid))) for col in range(len(grid[0]))]
    for row in grid:
        print(" ".join(f"{item:>{column_widths[col]}}" for col, item in enumerate(row)))
    pass

def compute_expression(a, b):
    """
    Compute the given mathematical expression for tuple (a, b).

    Parameters:
        a (float): First value of the tuple.
        b (float): Second value of the tuple.

    Returns:
        float: Result of the expression.
    """
    numerator = a * b * 0.3
    denominator = 0.5 * (a + b) ** 2 - 0.5 * (a + b)
    if numerator == 0:
        return 0
    result = (numerator / denominator)# * 100
    return result


# flowerplot: complete game plot state
class flowerplot:
    # grid: obj to do mathematical caluations
    class grid:
        # @numba.jit(nopython=True) 
        def __init__(self, grid_size, unavailable_squares, obj_a_locs, obj_b_locs):
            self.grid_size = grid_size
            self.unavailable_squares = unavailable_squares
            self.obj_a_locs = obj_a_locs
            self.obj_b_locs = obj_b_locs
            
            # placeholders
            # np.zeros? lol

            # store influence score per square for each flower a, b
            self.count_grid_a = np.full(self.grid_size, 0)
            self.count_grid_b = np.full(self.grid_size, 0)

            # raw locations of objects
            self.grid_unavail_sq = np.full(self.grid_size, 0)
            self.grid_obj_a = np.full(self.grid_size, 0)
            self.grid_obj_b = np.full(self.grid_size, 0)

            # fill raw
            self.fill_grid_info()

            # apply influence
            self.fill_grid_influence()
            # non valid positions should be accounted for now
            self.influence_map = np.array([[compute_expression(a_elem, b_elem) for a_elem, b_elem in zip(row_a, row_b)] for row_a, row_b in zip(self.count_grid_a, self.count_grid_b)])
        
            # return scores
            self.score_sum = np.sum(self.influence_map)
            a, b = self.grid_size
            square_count = a*b

            self.score_avgraw = self.score_sum / square_count
            # only account for unavailable
            # valid_square_count = square_count - len(self.unavailable_squares) - len(self.obj_a_locs) - len(self.obj_b_locs)
            valid_square_count = square_count - len(self.unavailable_squares) 
            self.score_avgnorm = self.score_sum / valid_square_count

            pass

        def print_tables(self):
            print("unavailable squares:")
            print_array(self.grid_unavail_sq)

            print("\nflower type a:")
            print_array(self.grid_obj_a)

            print("\nflower type a:")
            print_array(self.grid_obj_b)

            grid = self.influence_map

            # nodes with influence
            new_array = np.where(grid == 0, 1, 0)
            print("\ninfluenced_squares:")
            # print_array(new_array)
            # overlay flowers


            print("\nprobability:")
            print("\tsum:", self.score_sum)
            print("\tavg_norm:", self.score_avgnorm)

            # printing with print_array() results in untruncated digits being printed
            print(self.influence_map)

            pass

        # helper
        # raw positions of unavailable squares, flower a, flower b objects
        # @numba.jit(nopython=True) 
        def fill_grid_info(self):

            # fill with (0, 0) tuple
            # count_grid[:] = (0, 0)

            # doesnt include flowers
            # mark squares where nothing can be placed with 1
            # otherwise 0
            for sq in self.unavailable_squares:
                self.grid_unavail_sq[sq] = 1

            # mark flower type a locations with 1
            for sq in self.obj_a_locs:
                self.grid_obj_a[sq] = 1

            # mark flower type b locations with 1
            for sq in self.obj_b_locs:
                self.grid_obj_b[sq] = 1

            pass

        # helper
        # apply influence of flowers and account for unavailable squares
        # @numba.jit(nopython=True) 
        def fill_grid_influence(self):
            rows, cols = self.count_grid_a.shape

            # apply flower a influence
            for i in range(rows):
                for j in range(cols):
                    if self.grid_obj_a[i, j] == 1:
                        for x in range(max(0, i-1), min(i+2, rows)):
                            for y in range(max(0, j-1), min(j+2, cols)):
                                self.count_grid_a[x, y] += 1
            
            # apply flower b influence
            for i in range(rows):
                for j in range(cols):
                    if self.grid_obj_b[i, j] == 1:
                        for x in range(max(0, i-1), min(i+2, rows)):
                            for y in range(max(0, j-1), min(j+2, cols)):
                                self.count_grid_b[x, y] += 1
            
            # nullify unplaceable locations
            for i in range(rows):
                    for j in range(cols):
                        if(self.grid_unavail_sq[i, j] == 1 or 
                                    self.grid_obj_a[i, j] == 1 or
                                    self.grid_obj_b[i, j] == 1): 
                            self.count_grid_a[i, j] = 0
                            self.count_grid_b[i, j] = 0
            pass

        def get_grid_total_squares_influenced(self):
            # use self.influence_map
            # contains proper calculations incl. unavailable squares
            grid = self.influence_map
            rows, cols = grid.shape

            influenced_squares = 0

            for i in range(rows):
                for j in range(cols):
                    if grid[i, j] == 0:
                        influenced_squares += 1

            return influenced_squares

        def get_grid_score_sum(self):
            return self.score_sum
        
        def get_grid_score_avgraw(self):
            return self.score_avgraw
        
        def get_grid_score_avgnorm(self):
            return self.score_avgnorm


    # accept input from user defining flowerplot object
    # @numba.jit(nopython=True) 
    def __init__(self, grid_size, unavailable_squares, objects_a, objects_b):
        # grid size (a, b)
        self.grid_size = grid_size


        # pydantic?
        # def: location tuple (x, y)
        #   x: row number from 0 to a
        #   y: column number from 0 to b


        # list of unavailable spots on grid (location tuple)
        self.unavailable_squares = unavailable_squares

        # list of object type a locations
        self.obj_a_locs = objects_a
        self.obj_b_locs = objects_b

        # define grid to do probs
        self.grid_obj = self.grid(self.grid_size, self.unavailable_squares, self.obj_a_locs, self.obj_b_locs)

        # get score
        # self.score = calculate_grids(self.grid_size, self.unavailable_squares, self.obj_a_locs, self.obj_b_locs)

        # self.grid_obj.print_tables()

        # v2 calcs
        self.score_sum = self.grid_obj.get_grid_score_sum()
        self.score_avgraw = self.grid_obj.get_grid_score_avgraw()
        self.score_avgnorm = self.grid_obj.get_grid_score_avgnorm()
        pass

    # check if (x, y) is occupied or unavailable)
    def is_pos_avail(self, loc):
        if loc in self.unavailable_squares:
            return False
        if loc in self.obj_a_locs:
            return False
        if loc in self.obj_b_locs:
            return False
        return True
                

    def print_plot(self):
        grid = np.zeros(self.grid_size, dtype=object)

        for square in self.unavailable_squares:
            grid[square] = -1

        def print_flower_layout(grid, object_a, object_b):
            for square in object_a:
                grid[square] = 'A'

            for square in object_b:
                grid[square] = 'B'
            print_array(grid)
            pass

        print("plot sum: ", self.score_sum)
        print("plot avgnorm:", self.score_avgnorm)
        print("---")
        print_flower_layout(grid, self.obj_a_locs, self.obj_b_locs)
        print("---")
        pass

    def print_plot_debug(self):
        self.grid_obj.print_tables()
        pass

class plotsearch:
    # add comparability
    # fix incompatibility with priority queue
    # https://stackoverflow.com/questions/9292415/i-notice-i-cannot-use-priorityqueue-for-objects
    def __lt__(self, other):
        selfPriority = (self.cost)
        otherPriority = (other.cost)
        return selfPriority < otherPriority
    def __init__(self, cur_plot, cur_move, cur_move_type, prev_state): 
        # flowerplot object
        self.cur_plot = cur_plot
        
        # 'cost' of this plot
        # higher is better (maximize probability)
        # use pure sum rather than avgnorm
        self.cost = cur_plot.score_sum

        # current move
        # move that created current flowerplot state
        # (a, b) location tuple
        self.cur_move = cur_move

        # move type flower a/b
        self.cur_move_type = cur_move_type

        # previous_state
        # plotsearch object
        self.prev_state = prev_state

    def greedy_move_search(self, next_move_type, k=3, m=3, all_m=False):
        print("searching for move type: ", next_move_type)
        print()

        # print("cur board state: ")
        # self.cur_plot.print_plot()

        # based on previous move guess at some optimal locations
        # 
        # if step_type == 'S':
        #     pass
        
        next_moves = []

        last_move = self.cur_move
        
        # # test
        # next_move_type = 'A'
        # last_move = (1, 1)

        board_size = self.cur_plot.grid_size
        a, b = board_size
        print("board size: ", board_size)
        # search in radius of move
        i, j = last_move
        print("last move: ", last_move)
        radius = 10
        print("\tradius: ", radius)
        print("")
        i_min = i - radius
        i_max = i + radius

        j_min = j - radius
        j_max = j + radius
        
        # print("i_min: ", i_min)
        # print("i_max: ", i_max)
        # print("j_min: ", j_min)
        # print("i_max: ", i_max)

        # manually check bounds
        if i_min < 0: 
            i_min = 0
        if j_min < 0:
            j_min = 0
        if i_max > a:
            i_max = a
        if j_max > b:
            j_max = b
        
        # print("i_min: ", i_min)
        # print("i_max: ", i_max)
        # print("j_min: ", j_min)
        # print("i_max: ", i_max)

        print()

        grid_size = self.cur_plot.grid_size
        unavailable_squares = self.cur_plot.unavailable_squares
        cur_a_locs = self.cur_plot.obj_a_locs
        cur_b_locs = self.cur_plot.obj_b_locs

        # # test
        # cur_b_locs = cur_b_locs + [(1, 1)]

        next_possible_plots = []

        # search using m flowers as a seed 
        # randomly sample
        seed_flowers = []
        if all_m is False:
            if next_move_type == 'A':
                # check if list is long enough
                if len(cur_a_locs) < m:
                    m = len(cur_b_locs)
                seed_flowers = random.sample(cur_b_locs, m)
            elif next_move_type == 'B':
                if len(cur_a_locs) < m:
                    m = len(cur_a_locs)
                seed_flowers = random.sample(cur_a_locs, m)
        else:
            if next_move_type == 'A':
                seed_flowers = cur_b_locs
                m = len(cur_b_locs)
            elif next_move_type == 'B':
                seed_flowers = cur_a_locs
                m = len(cur_a_locs)

        for seed_flower in seed_flowers:
            # print("seed_addr: ", seed_flower)
            for x in range(i_min, i_max):
                for y in range(j_min, j_max):
                    # print("move pos: ", (x, y))
                    
                    # check for collisions at desired location
                    if self.cur_plot.is_pos_avail((x, y)):
                        next_move_a_locs = []
                        next_move_b_locs = []
                        if next_move_type == 'A':
                            next_move_a_locs = cur_a_locs + [(x, y)]
                            next_move_b_locs = cur_b_locs
                        elif next_move_type == 'B':
                            next_move_a_locs = cur_a_locs
                            next_move_b_locs = cur_b_locs + [(x, y)]
                        
                        plot = flowerplot(grid_size, unavailable_squares, next_move_a_locs, next_move_b_locs)
                        
                        # plot.print_plot()
                        
                        next_move_plotsearch = plotsearch(plot, (x, y), next_move_type, last_move)
                        # next_possible_plots.append(plot)
                        next_possible_plots.append((plot.score_sum, next_move_plotsearch))
                        
                    else:
                        # position is unavailable
                        pass
                    pass
            
        # sort 
        # next_possible_plots.sort(reverse=True, key=lambda x: x.score_sum)
        next_possible_plots.sort(reverse=True, key=lambda x: x[0])

        # select top k results
        i = 0
        for plot in next_possible_plots:
            score, plotsearch_node = plot
            # print("score: ", score)
            # plotsearch_node.cur_plot.print_plot()
            
            next_moves.append(plot)

            i+=1
            if i == k:
                break
            pass

        # list of plotsearch objects
        return next_moves

    def greedy_move_search_v2(self, next_move_type, k=3, m=3, all_m=False):
        
        
        print("searching for move type: ", next_move_type)
        print()



        # print("cur board state: ")
        # self.cur_plot.print_plot()

        # based on previous move guess at some optimal locations
        # 
        # if step_type == 'S':
        #     pass
        
        next_moves = []

        last_move = self.cur_move

        # # test
        # next_move_type = 'A'
        # last_move = (1, 1)

        board_size = self.cur_plot.grid_size
        a, b = board_size
        # print("board size: ", board_size)
        # # search in radius of move
        # i, j = last_move
        # print("last move: ", last_move)
        # radius = 10
        # print("\tradius: ", radius)
        # print("")
        # i_min = i - radius
        # i_max = i + radius

        # j_min = j - radius
        # j_max = j + radius
        
        # # print("i_min: ", i_min)
        # # print("i_max: ", i_max)
        # # print("j_min: ", j_min)
        # # print("i_max: ", i_max)

        # # manually check bounds
        # if i_min < 0: 
        #     i_min = 0
        # if j_min < 0:
        #     j_min = 0
        # if i_max > a:
        #     i_max = a
        # if j_max > b:
        #     j_max = b
        
        # # print("i_min: ", i_min)
        # # print("i_max: ", i_max)
        # # print("j_min: ", j_min)
        # # print("i_max: ", i_max)

        # print()

        grid_size = self.cur_plot.grid_size
        unavailable_squares = self.cur_plot.unavailable_squares
        cur_a_locs = self.cur_plot.obj_a_locs
        cur_b_locs = self.cur_plot.obj_b_locs

        # # test
        # cur_b_locs = cur_b_locs + [(1, 1)]

        next_possible_plots = []

        # search using m flowers as a seed 
        # randomly sample
        # seed_flowers = []
        # if all_m is False:
        #     if next_move_type == 'A':
        #         # check if list is long enough
        #         if len(cur_a_locs) < m:
        #             m = len(cur_b_locs)
        #         seed_flowers = random.sample(cur_b_locs, m)
        #     elif next_move_type == 'B':
        #         if len(cur_a_locs) < m:
        #             m = len(cur_a_locs)
        #         seed_flowers = random.sample(cur_a_locs, m)
        # else:
        #     if next_move_type == 'A':
        #         seed_flowers = cur_b_locs
        #         m = len(cur_b_locs)
        #     elif next_move_type == 'B':
        #         seed_flowers = cur_a_locs
        #         m = len(cur_a_locs)

        # for seed_flower in seed_flowers:
            # print("seed_addr: ", seed_flower)
        for x in range(a):
            for y in range(b):
                # print("move pos: ", (x, y))
                
                # check for collisions at desired location
                if self.cur_plot.is_pos_avail((x, y)):
                    next_move_a_locs = []
                    next_move_b_locs = []
                    if next_move_type == 'A':
                        next_move_a_locs = cur_a_locs + [(x, y)]
                        next_move_b_locs = cur_b_locs
                    elif next_move_type == 'B':
                        next_move_a_locs = cur_a_locs
                        next_move_b_locs = cur_b_locs + [(x, y)]
                    
                    plot = flowerplot(grid_size, unavailable_squares, next_move_a_locs, next_move_b_locs)
                    
                    # plot.print_plot()
                    
                    next_move_plotsearch = plotsearch(plot, (x, y), next_move_type, last_move)
                    # next_possible_plots.append(plot)
                    next_possible_plots.append((plot.score_sum, next_move_plotsearch))
                    
                else:
                    # position is unavailable
                    pass
                pass
            
        # sort 
        # next_possible_plots.sort(reverse=True, key=lambda x: x.score_sum)
        next_possible_plots.sort(reverse=True, key=lambda x: x[0])

        # select top k results
        i = 0
        for plot in next_possible_plots:
            score, plotsearch_node = plot
            # print("score: ", score)
            # plotsearch_node.cur_plot.print_plot()
            
            next_moves.append(plot)

            i+=1
            if i == k:
                break
            pass

        # list of plotsearch objects
        return next_moves

    def is_start_node(self):
        if self.prev_state == None:
            return True
        return False
    
    def greedy_move_search_v3(self, next_move_type, k=3, m=3, all_m=False):
        
        
        print("searching for move type: ", next_move_type)
        print()



        # print("cur board state: ")
        # self.cur_plot.print_plot()

        # based on previous move guess at some optimal locations
        # 
        # if step_type == 'S':
        #     pass
        
        next_moves = []

        last_move = self.cur_move

        # # test
        # next_move_type = 'A'
        # last_move = (1, 1)

        board_size = self.cur_plot.grid_size
        a, b = board_size
        # print("board size: ", board_size)
        # # search in radius of move
        # i, j = last_move
        # print("last move: ", last_move)
        # radius = 10
        # print("\tradius: ", radius)
        # print("")
        # i_min = i - radius
        # i_max = i + radius

        # j_min = j - radius
        # j_max = j + radius
        
        # # print("i_min: ", i_min)
        # # print("i_max: ", i_max)
        # # print("j_min: ", j_min)
        # # print("i_max: ", i_max)

        # # manually check bounds
        # if i_min < 0: 
        #     i_min = 0
        # if j_min < 0:
        #     j_min = 0
        # if i_max > a:
        #     i_max = a
        # if j_max > b:
        #     j_max = b
        
        # # print("i_min: ", i_min)
        # # print("i_max: ", i_max)
        # # print("j_min: ", j_min)
        # # print("i_max: ", i_max)

        # print()

        grid_size = self.cur_plot.grid_size
        unavailable_squares = self.cur_plot.unavailable_squares
        cur_a_locs = self.cur_plot.obj_a_locs
        cur_b_locs = self.cur_plot.obj_b_locs

        # # test
        # cur_b_locs = cur_b_locs + [(1, 1)]

        next_possible_plots = []

        # search using m flowers as a seed 
        # randomly sample
        # seed_flowers = []
        # if all_m is False:
        #     if next_move_type == 'A':
        #         # check if list is long enough
        #         if len(cur_a_locs) < m:
        #             m = len(cur_b_locs)
        #         seed_flowers = random.sample(cur_b_locs, m)
        #     elif next_move_type == 'B':
        #         if len(cur_a_locs) < m:
        #             m = len(cur_a_locs)
        #         seed_flowers = random.sample(cur_a_locs, m)
        # else:
        #     if next_move_type == 'A':
        #         seed_flowers = cur_b_locs
        #         m = len(cur_b_locs)
        #     elif next_move_type == 'B':
        #         seed_flowers = cur_a_locs
        #         m = len(cur_a_locs)

        # for seed_flower in seed_flowers:
            # print("seed_addr: ", seed_flower)
        for x in range(a):
            for y in range(b):
                # print("move pos: ", (x, y))
                
                # check for collisions at desired location
                if self.cur_plot.is_pos_avail((x, y)):
                    next_move_a_locs = []
                    next_move_b_locs = []
                    if next_move_type == 'A':
                        next_move_a_locs = cur_a_locs + [(x, y)]
                        next_move_b_locs = cur_b_locs
                    elif next_move_type == 'B':
                        next_move_a_locs = cur_a_locs
                        next_move_b_locs = cur_b_locs + [(x, y)]
                    
                    plot = flowerplot(grid_size, unavailable_squares, next_move_a_locs, next_move_b_locs)
                    
                    # plot.print_plot()
                    
                    next_move_plotsearch = plotsearch(plot, (x, y), next_move_type, last_move)
                    # next_possible_plots.append(plot)
                    # + count_values_around_cell(next_move_plotsearch.cur_plot.grid_obj.influence_map, x, y)
                    next_possible_plots.append((plot.score_sum, next_move_plotsearch))
                    # print(plot.score_avgnorm)
                    
                else:
                    # position is unavailable
                    pass
                pass
            
        # sort 
        # next_possible_plots.sort(reverse=True, key=lambda x: x.score_sum)
        next_possible_plots.sort(reverse=True, key=lambda x: x[0])
        updated_next_possible_plots = []
        for plot in next_possible_plots[:2]:
            unavailable_squares = plot[1].cur_plot.unavailable_squares
            cur_a_locs = plot[1].cur_plot.obj_a_locs
            cur_b_locs = plot[1].cur_plot.obj_b_locs
            # last_move = plot[1].cur_move.type
            for x in range(a):
                for y in range(b):
                    if plot[1].cur_plot.is_pos_avail((x, y)):
                        next_move_a_locs = []
                        next_move_b_locs = []
                        # print(last_move)
                        if next_move_type == 'B':
                            next_move_a_locs = cur_a_locs + [(x, y)]
                            next_move_b_locs = cur_b_locs
                        elif next_move_type == 'A':
                            next_move_a_locs = cur_a_locs
                            next_move_b_locs = cur_b_locs + [(x, y)]

                        # print(next_move_a_locs)
                        # print(next_move_b_locs)
                    
                        new_plot = flowerplot(grid_size, unavailable_squares, next_move_a_locs, next_move_b_locs)
                        new_plotsearch = plotsearch(new_plot, (x, y), next_move_type, last_move)

                    # Append the new plot to the existing ones
                    # updated_next_possible_plots = next_possible_plots + [(new_plot.score_sum, new_plotsearch)]
                        updated_next_possible_plots.append((new_plot.score_sum+plot[0], new_plotsearch, plot))
                        # next_possible_plots.append((new_plot.score_sum+plot[0], new_plotsearch))
                    else:
                    # position is unavailable
                        pass
                    pass

        # next_possible_plots = updated_next_possible_plots
        print("oLD")
        for plots in next_possible_plots[:3]:
            print(plots[0])
            print(plots[1].cur_plot.print_plot())
        # print((next_possible_plots[0][0]))
        next_possible_plots.sort(reverse=True, key=lambda x: x[0])
        updated_next_possible_plots.sort(reverse=True, key=lambda x: x[0])
        # might need a check instead of just inserting to the front but whatever
        if len(updated_next_possible_plots) >0.05:
            print("check")
            print(next_possible_plots[0][0]-next_possible_plots[1][0])
            print((updated_next_possible_plots[0][0]-updated_next_possible_plots[1][0])-(next_possible_plots[0][0]-next_possible_plots[1][0]))
            if next_possible_plots[0][0]-next_possible_plots[1][0] != 0:
                if ((updated_next_possible_plots[0][0]-updated_next_possible_plots[1][0])-(next_possible_plots[0][0]-next_possible_plots[1][0]) >= 0):
                    next_possible_plots.insert(0, updated_next_possible_plots[0][2])
            # print(updated_next_possible_plots[2])
        # print((next_possible_plots[0][0]))
        print("UPDATED")
        for plots in updated_next_possible_plots[:3]:
            print(plots[0])
        #     # print(plots[1].cur_plot.print_plot())
        #     print(plots[1].cur_plot.print_plot())
        # updated_next_possible_plots.sort(reverse=True, key=lambda x: x[0])

        # select top k results
        i = 0
        for plot in next_possible_plots:
            score, plotsearch_node = plot
            # print("score: ", score)
            # plotsearch_node.cur_plot.print_plot()
            
            next_moves.append(plot)

            i+=1
            if i == k:
                break
            pass

        # list of plotsearch objects
        return next_moves

    def is_start_node(self):
        if self.prev_state == None:
            return True
        return False

def algo_greedy_forward_search(grid_size, unavailable_squares, start_seed_location, start_move_type):
    
    # frontier = PriorityQueue()

    # pick first move
    start_move = start_seed_location
    # hardcoded for now
    # (1, 0) for now
    # start_move = (4, 4)
    # start_move_type = 'A'

    # tmp
    # start_move = (4, 4)



    object_a_list = [start_move]
    object_b_list = []

    # # tmp
    # start_move_type = 'B'
    # object_b_list = object_b_list + [(4,3)]

    # usually previous plotsearch object reference
    prev_move = None

    start_plot = flowerplot(grid_size, unavailable_squares, object_a_list, object_b_list)
    start_move = plotsearch(start_plot, start_move, start_move_type, prev_move)

    # end state
    # when max number of moves have been taken
    positions = generate_positions(grid_size)
    positions = [elem for elem in positions if elem not in unavailable_squares]

    max_moves = int(math.sqrt(len(positions))) + 1

    # on 10x0 max moves is 10
    # tmp
    # best around 20, drops w 24
    # max_moves = 20
    max_moves = 26

    # count steps taken
    cur_move_count = 1 
    
    # check for end state status
    if cur_move_count == max_moves:
        # should be in while frontier loop
        pass


    # other criteria for end state in future

    # load next possible moves
    # priority queue sorts moves by move w highest positive delta in score

    # next should be small step
    # step_type = 'S'

    next_moves = []
    if start_move_type == 'A':
        next_moves = start_move.greedy_move_search(next_move_type='B')
    elif start_move_type == 'B':
        next_moves = start_move.greedy_move_search(next_move_type='A')

    pass

    print("start done\n")

    for move in next_moves:
        # list contains tuple of (plot score, plotsearch obj)
        print("plot score:", move[0])
        move[1].cur_plot.print_plot()
        # frontier.put(move)

    # take top scoring plot for next move

    print("")

    # # make best move
    next_move_score, next_move = next_moves[0]
    next_move_plot = plotsearch(cur_plot = next_move.cur_plot, cur_move = next_move.cur_move, cur_move_type = next_move.cur_move_type, prev_state = start_move)

    # mark move as taken
    # next node will be second move
    # since first move has to be seeded
    cur_move_count += 1

    # pick next move to make
    # alternate between picking 'A' and 'B'
    # randomly pick existing next move from existing plant list type a/b

    # sanity checks
    print("starting next move...")

    next_move_plot.cur_plot.print_plot()
    print("\tplotsearch: ")
    print("\t\tcur_move: ", next_move_plot.cur_move)
    print("\t\tcur_move_type: ", next_move_plot.cur_move_type)
    print("\t\tprev_move: ", next_move_plot.prev_state.cur_move)
    print("\t\tprev_move_type: ", next_move_plot.prev_state.cur_move_type)

    prev_move_plot = next_move_plot
    prev_move_type = next_move_plot.cur_move_type
    current_score = next_move_plot.cost

    # manually save best move
    best_move_plot = next_move_plot
    best_move_type = next_move_plot.cur_move_type
    best_score = next_move_plot.cost
    best_score_num_plants = cur_move_count

    # run search algo
    while cur_move_count < max_moves:
        # get next move status
        print("move count: ", cur_move_count)
        print("\nnext move: ")
        print("prev move:", prev_move_plot.cur_move)
        print("prev_move_type:", prev_move_type)
        previous_score = current_score
        print("\t\t\t\thigh score: ", best_score)
        print("\t\t\t\tplants: ", best_score_num_plants)
        print("\t\t\t\t\tcurrent score: ", previous_score)


        next_moves = []
        if prev_move_type == 'A':
            # next_moves = prev_move_plot.greedy_move_search(next_move_type='B')
            next_moves = prev_move_plot.greedy_move_search(next_move_type='B', all_m=True)
            pass
        elif prev_move_type == 'B':
            # next_moves = prev_move_plot.greedy_move_search(next_move_type='A')
            next_moves = prev_move_plot.greedy_move_search(next_move_type='A', all_m=True)
            pass

        # print("best moves:", )

        # for move in next_moves:
        #     move[1].cur_plot.print_plot()

        # make best move
        next_move_score, next_move = next_moves[0]
        next_move_plot = plotsearch(cur_plot = next_move.cur_plot, cur_move = next_move.cur_move, cur_move_type = next_move.cur_move_type, prev_state = start_move)
        current_score = next_move_score

        next_move_plot.cur_plot.print_plot()
        print("\tplotsearch: ")
        print("\t\tcur_move: ", next_move_plot.cur_move)
        print("\t\tcur_move_type: ", next_move_plot.cur_move_type)
        print("\t\tprev_move: ", next_move_plot.prev_state.cur_move)
        print("\t\tprev_move_type: ", next_move_plot.prev_state.cur_move_type)

        prev_move_plot = next_move_plot
        prev_move_type = next_move_plot.cur_move_type


        # tmp
        # return []
    
        # increment and continue
        cur_move_count += 1
        if current_score > best_score:
            best_score = current_score
            best_move_plot = next_move_plot
            best_move_type = next_move.cur_move_type
            best_score_num_plants = cur_move_count
        pass

    # save queue size
    # queue_histmaxsize = frontier.qsize()


    # # while not done loop through priority queue
    # # priority queue object: (score, plotsearch_obj)
    # while frontier.empty() is False:
    #     # exit criterion: score has not improved 

    #     pass

    # final answer is previous move 
    # list only has first seeded run
    #todo: future add # of seeds, return list of tries based on seed

    # return [(prev_move_plot.cost, prev_move_plot.cur_plot.obj_a_locs, prev_move_plot.cur_plot.obj_b_locs, prev_move_plot.cur_plot)]

    # return best obj
    print("search done\n---\n")
    print("best plot: {} flowers".format(best_score_num_plants))
    best_move_plot.cur_plot.print_plot()
    return [(best_move_plot.cost, best_move_plot.cur_plot.obj_a_locs, best_move_plot.cur_plot.obj_b_locs, best_move_plot.cur_plot)]

# improved heuristic
# 
def algo_greedy_forward_search_v2(grid_size, unavailable_squares, start_seed_location, start_move_type, debug_print=False):
    
    # frontier = PriorityQueue()

    # pick first move
    # start_move = start_seed_location
    # hardcoded for now
    # (1, 0) for now
    # start_move = (4, 4)
    # start_move_type = 'A'

    # tmp
    # start_move = (4, 4)

    # full map of possible seeds for given flowerplot
    seeds_list = []
    x, y = grid_size
    for i in range(x):
        for j in range(y):
            if (i, j) in unavailable_squares:
                pass
            else:
                print("seed: ", (i, j))
                seeds_list.append((i, j))

    print("starting seeds:", len(seeds_list))
    
    seed_results = []
    for seed in seeds_list:
        start_move = seed
        start_move_type = 'A'
        object_a_list = [seed]
        object_b_list = []
        prev_move = None

        start_plot = flowerplot(grid_size, unavailable_squares, object_a_list, object_b_list)
        start_move = plotsearch(start_plot, start_move, start_move_type, prev_move)
        
        
        positions = generate_positions(grid_size)
        positions = [elem for elem in positions if elem not in unavailable_squares]

        # change to count down from available moves
        max_moves = len(positions) - len(unavailable_squares)

        print("max moves: ", max_moves)


        # account for starting 2 moves
        max_moves -= 2
        cur_move_count = 1

        next_moves = []
        if start_move_type == 'A':
            next_moves = start_move.greedy_move_search_v2(next_move_type='B')
        elif start_move_type == 'B':
            next_moves = start_move.greedy_move_search_v2(next_move_type='A')


        # load next possible moves
        # priority queue sorts moves by move w highest positive delta in score

        if(debug_print):
            print("start done\n\n")

        for move in next_moves:
            # list contains tuple of (plot score, plotsearch obj)

            if(debug_print):
                print("plot score:", move[0])
            
            move[1].cur_plot.print_plot()
            # frontier.put(move)

        # take top scoring plot for next move

        # # make best move
        next_move_score, next_move = next_moves[0]
        next_move_plot = plotsearch(cur_plot = next_move.cur_plot, cur_move = next_move.cur_move, cur_move_type = next_move.cur_move_type, prev_state = start_move)

        # mark move as taken
        # next node will be second move
        # since first move has to be seeded
        cur_move_count += 1

        # pick next move to make
        # alternate between picking 'A' and 'B'
        # randomly pick existing next move from existing plant list type a/b

        # sanity checks
        if(debug_print):    
            print("starting next move...")
            next_move_plot.cur_plot.print_plot()
            print("\tplotsearch: ")
            print("\t\tcur_move: ", next_move_plot.cur_move)
            print("\t\tcur_move_type: ", next_move_plot.cur_move_type)
            print("\t\tprev_move: ", next_move_plot.prev_state.cur_move)
            print("\t\tprev_move_type: ", next_move_plot.prev_state.cur_move_type)

        # advance forward
        prev_move_plot = next_move_plot
        prev_move_type = next_move_plot.cur_move_type
        current_score = next_move_plot.cost

        # manually save best move
        best_move_plot = next_move_plot
        best_move_type = next_move_plot.cur_move_type
        best_score = next_move_plot.cost
        best_score_num_plants = cur_move_count

        # run search algo
        while max_moves != 0:
            print("moves left: ", max_moves)
            if(debug_print):
                print("moves left: ", max_moves)
                # get next move status
                print("move count: ", cur_move_count)
                print("\nnext move: ")
                print("prev move:", prev_move_plot.cur_move)
                print("prev_move_type:", prev_move_type)
                previous_score = current_score
                print("\t\t\t\thigh score: ", best_score)
                print("\t\t\t\tplants: ", best_score_num_plants)
                print("\t\t\t\t\tcurrent score: ", previous_score)


            next_moves = []
            if prev_move_type == 'A':
                # next_moves = prev_move_plot.greedy_move_search(next_move_type='B')
                next_moves = prev_move_plot.greedy_move_search_v2(next_move_type='B', all_m=True)
                pass
            elif prev_move_type == 'B':
                # next_moves = prev_move_plot.greedy_move_search(next_move_type='A')
                next_moves = prev_move_plot.greedy_move_search_v2(next_move_type='A', all_m=True)
                pass

            if next_move is []:
                print("no moves left!")
                break
            # print("best moves:", )

            # for move in next_moves:
            #     move[1].cur_plot.print_plot()

            # make best move
            next_move_score, next_move = next_moves[0]
            next_move_plot = plotsearch(cur_plot = next_move.cur_plot, cur_move = next_move.cur_move, cur_move_type = next_move.cur_move_type, prev_state = start_move)
            current_score = next_move_score

            if(True):
                next_move_plot.cur_plot.print_plot()
                print("\tplotsearch: ")
                print("\t\tcur_move: ", next_move_plot.cur_move)
                print("\t\tcur_move_type: ", next_move_plot.cur_move_type)
                print("\t\tprev_move: ", next_move_plot.prev_state.cur_move)
                print("\t\tprev_move_type: ", next_move_plot.prev_state.cur_move_type)

            prev_move_plot = next_move_plot
            prev_move_type = next_move_plot.cur_move_type


            # tmp
            # return []
        
            # increment and continue
            cur_move_count += 1
            # remove avail space
            max_moves -= 1
            if current_score > best_score:
                best_score = current_score
                best_move_plot = next_move_plot
                best_move_type = next_move.cur_move_type
                best_score_num_plants = cur_move_count
            pass

        # return best obj
        print("search done\n---\n")
        print("best plot: {} flowers".format(best_score_num_plants))
        best_move_plot.cur_plot.print_plot()
        seed_results.append((best_move_plot.cost, best_move_plot.cur_plot.obj_a_locs, best_move_plot.cur_plot.obj_b_locs, best_move_plot.cur_plot))
    
    # sort for best seed result
    seed_results.sort(reverse=True, key=lambda x: x[0])
    # print("seed results:", len(seed_results))
    # print(seed_results)
    # return seed_results

    # print(type(seed_results))
    # print(type(seed_results[0]))


    best_move_plot_cost, best_move_plot_cur_plot_obj_a_locs, best_move_plot_cur_plot_obj_b_locs, best_move_plot_cur_plot = seed_results[0]

    print("best seed plot: {} flowers".format(len(best_move_plot_cur_plot_obj_a_locs) + len(best_move_plot_cur_plot_obj_b_locs)))    
    best_move_plot_cur_plot.print_plot()
    return seed_results


def algo_greedy_forward_search_v3(grid_size, unavailable_squares, start_seed_location, start_move_type, debug_print=False):
    
    # frontier = PriorityQueue()

    # pick first move
    # start_move = start_seed_location
    # hardcoded for now
    # (1, 0) for now
    # start_move = (4, 4)
    # start_move_type = 'A'

    # tmp
    # start_move = (4, 4)

    # full map of possible seeds for given flowerplot
    seeds_list = []
    x, y = grid_size
    for i in range(x):
        for j in range(y):
            if (i, j) in unavailable_squares:
                pass
            else:
                print("seed: ", (i, j))
                seeds_list.append((i, j))

    print("starting seeds:", len(seeds_list))
    
    seed_results = []
    for seed in seeds_list:
        start_move = seed
        start_move_type = 'A'
        object_a_list = [seed]
        object_b_list = []
        prev_move = None

        start_plot = flowerplot(grid_size, unavailable_squares, object_a_list, object_b_list)
        start_move = plotsearch(start_plot, start_move, start_move_type, prev_move)
        
        
        positions = generate_positions(grid_size)
        positions = [elem for elem in positions if elem not in unavailable_squares]

        # change to count down from available moves
        max_moves = len(positions) - len(unavailable_squares)

        print("max moves: ", max_moves)


        # account for starting 2 moves
        max_moves -= 2
        cur_move_count = 1

        next_moves = []
        if start_move_type == 'A':
            next_moves = start_move.greedy_move_search_v3(next_move_type='B')
        elif start_move_type == 'B':
            next_moves = start_move.greedy_move_search_v3(next_move_type='A')


        # load next possible moves
        # priority queue sorts moves by move w highest positive delta in score

        if(debug_print):
            print("start done\n\n")

        for move in next_moves:
            # list contains tuple of (plot score, plotsearch obj)

            if(debug_print):
                print("plot score:", move[0])
            
            move[1].cur_plot.print_plot()
            # frontier.put(move)

        # take top scoring plot for next move

        # # make best move
        next_move_score, next_move = next_moves[0]
        next_move_plot = plotsearch(cur_plot = next_move.cur_plot, cur_move = next_move.cur_move, cur_move_type = next_move.cur_move_type, prev_state = start_move)

        # mark move as taken
        # next node will be second move
        # since first move has to be seeded
        cur_move_count += 1

        # pick next move to make
        # alternate between picking 'A' and 'B'
        # randomly pick existing next move from existing plant list type a/b

        # sanity checks
        if(debug_print):    
            print("starting next move...")
            next_move_plot.cur_plot.print_plot()
            print("\tplotsearch: ")
            print("\t\tcur_move: ", next_move_plot.cur_move)
            print("\t\tcur_move_type: ", next_move_plot.cur_move_type)
            print("\t\tprev_move: ", next_move_plot.prev_state.cur_move)
            print("\t\tprev_move_type: ", next_move_plot.prev_state.cur_move_type)

        # advance forward
        prev_move_plot = next_move_plot
        prev_move_type = next_move_plot.cur_move_type
        current_score = next_move_plot.cost

        # manually save best move
        best_move_plot = next_move_plot
        best_move_type = next_move_plot.cur_move_type
        best_score = next_move_plot.cost
        best_score_num_plants = cur_move_count

        # run search algo
        while max_moves != 0:
            print("moves left: ", max_moves)
            if(debug_print):
                print("moves left: ", max_moves)
                # get next move status
                print("move count: ", cur_move_count)
                print("\nnext move: ")
                print("prev move:", prev_move_plot.cur_move)
                print("prev_move_type:", prev_move_type)
                previous_score = current_score
                print("\t\t\t\thigh score: ", best_score)
                print("\t\t\t\tplants: ", best_score_num_plants)
                print("\t\t\t\t\tcurrent score: ", previous_score)


            next_moves = []
            next_moves_B = prev_move_plot.greedy_move_search_v3(next_move_type='B', all_m=True)
            next_moves_A = prev_move_plot.greedy_move_search_v3(next_move_type='A', all_m=True)
            # if next_move is []:
            #     print("no moves left!")
            #     break
            # print("best moves:", )
            if (len(next_moves_B) and len(next_moves_A)) == 0:
                print("no moves left!")
                break
            print("best moves:", )



            # for move in next_moves:
            #     move[1].cur_plot.print_plot()
            # fallback check for when there are no moves by one
            if len(next_moves_A) == 0:
                # print("crap is empty")
                # print(next_moves_B)
                next_moves_A[0][0] = next_moves_B[0][0]
            elif len(next_moves_B) == 0:
                # print("crap _bis empty")
                next_moves_B[0][0] = next_moves_A[0][0]
            if (next_moves_A[0][0] == next_moves_B[0][0]):
                # coinflip lmao
                next_moves = random.choice([next_moves_A, next_moves_B])
            elif (next_moves_A[0][0] > next_moves_B[0][0]):
                # no coinfli
                # print(prev_move_type)
                # if (prev_move_type == "B"):
                #     for i in next_moves_A:
                #         print("hello")
                #         # print(i)
                #         for j in next_moves_B:
                #             # print(j)
                #             if (i[0] == j[0]):
                #                 print("TRUE")
                #                 next_moves = next_moves_B
                #                 break
                #             else:
                #                 next_moves = next_moves_A
                                
                # else:
                #     next_moves = next_moves_A
                next_moves = next_moves_A

            else:
                # if (prev_move_type == "A"):
                #     for i in next_moves_A:
                #         # print("hello")
                #         for j in next_moves_B:
                #             if (i[0] == j[0]):
                #                 print("TRUE")
                #                 next_moves = next_moves_A
                #                 break
                #             else:
                #                 next_moves = next_moves_B
                                
                # else:
                #     next_moves = next_moves_B
                next_moves = next_moves_B
            # print(next_moves)

            # make best move
            next_move_score, next_move = next_moves[0]
            next_move_plot = plotsearch(cur_plot = next_move.cur_plot, cur_move = next_move.cur_move, cur_move_type = next_move.cur_move_type, prev_state = start_move)
            current_score = next_move_score

            if(True):
                next_move_plot.cur_plot.print_plot()
                print("\tplotsearch: ")
                print("\t\tcur_move: ", next_move_plot.cur_move)
                print("\t\tcur_move_type: ", next_move_plot.cur_move_type)
                print("\t\tprev_move: ", next_move_plot.prev_state.cur_move)
                print("\t\tprev_move_type: ", next_move_plot.prev_state.cur_move_type)

            prev_move_plot = next_move_plot
            prev_move_type = next_move_plot.cur_move_type


            # tmp
            # return []
        
            # increment and continue
            cur_move_count += 1
            # remove avail space
            max_moves -= 1
            if current_score > best_score:
                best_score = current_score
                best_move_plot = next_move_plot
                best_move_type = next_move.cur_move_type
                best_score_num_plants = cur_move_count
            pass

        # return best obj
        print("search done\n---\n")
        print("best plot: {} flowers".format(best_score_num_plants))
        best_move_plot.cur_plot.print_plot()
        seed_results.append((best_move_plot.cost, best_move_plot.cur_plot.obj_a_locs, best_move_plot.cur_plot.obj_b_locs, best_move_plot.cur_plot))
    
    # sort for best seed result
    seed_results.sort(reverse=True, key=lambda x: x[0])
    # print("seed results:", len(seed_results))
    # print(seed_results)
    # return seed_results

    # print(type(seed_results))
    # print(type(seed_results[0]))


    best_move_plot_cost, best_move_plot_cur_plot_obj_a_locs, best_move_plot_cur_plot_obj_b_locs, best_move_plot_cur_plot = seed_results[0]

    print("best seed plot: {} flowers".format(len(best_move_plot_cur_plot_obj_a_locs) + len(best_move_plot_cur_plot_obj_b_locs)))    
    best_move_plot_cur_plot.print_plot()
    return seed_results


# given a tuple (a, b)
# return all combinations of (0-a, 0-b)
def generate_positions(grid_size):
    return [(x, y) for x in range(grid_size[0]) for y in range(grid_size[1])]

def algo_threaded_bruteforce(grid_size, unavailable_squares):
    def generate_combinations(grid_size, unavailable_squares):
        positions = generate_positions(grid_size)
        positions = [elem for elem in positions if elem not in unavailable_squares]
        total_positions = int(math.sqrt(len(positions))) + 1

        print("max items on plot: ", total_positions)

        results = []

        with concurrent.futures.ThreadPoolExecutor() as executor:
            futures = []

            for num_objects_a in range(total_positions + 1):
                for num_objects_b in range(total_positions - num_objects_a + 1):
                    combinations_a = itertools.combinations(positions, num_objects_a)

                    for combo_a in combinations_a:
                        available_positions_for_b = [p for p in positions if p not in unavailable_squares]
                        available_positions_for_b = [p for p in available_positions_for_b if p not in combo_a]

                        combinations_b = itertools.combinations(available_positions_for_b, num_objects_b)

                        for combo_b in combinations_b:
                            futures.append(executor.submit(calculate_score, grid_size, unavailable_squares, combo_a, combo_b))

            for future in concurrent.futures.as_completed(futures):
                results.append(future.result())

        results.sort(reverse=True, key=lambda x: x[0])
        return results

    # format of return list to runner code
    #todo: fix related code to return either plotsearch obj or flowerplot obj
    def calculate_score(grid_size, unavailable_squares, combo_a, combo_b):
        plot = flowerplot(grid_size, unavailable_squares, combo_a, combo_b)
        return plot.score_avgnorm, combo_a, combo_b, plot

    # Example usage
    # grid_size = (2, 3)
    # unavailable_squares = [(0, 0), (0, 2), (1, 2)]  # Add your unavailable squares
    results = generate_combinations(grid_size, unavailable_squares)
    return results


def print_top_k_results(results, grid_size, unavailable_squares, k=3):
    i = 0
    for result in results:
        # print(result)
        score, items_a, items_b, cur_plot = result

        grid = np.zeros(grid_size, dtype=object)

        for square in unavailable_squares:
            grid[square] = -1

        def print_flower_layout(grid, object_a, object_b):
            for square in object_a:
                grid[square] = 'A'

            for square in object_b:
                grid[square] = 'B'

            # pp.pprint(grid, width=120, indent=4)
            print_array(grid)

            pass
        print("score: ", score)
        print()
        print_flower_layout(grid, items_a, items_b)
        print('---\n')

        i += 1
        if(i == k):
            break
    pass

# list of flowerplot objects
def print_top_k_results_v2(results, k=3, all=False):
    i = 0
    grid_size = results[0].grid_size
    unavailable_squares = results[0].unavailable_squares

    # sorted_results = sorted(results, key=lambda plot: plot.score_sum)

    results.sort(reverse=True, key=lambda x: x.score_sum)

    for result in results:
        # print(result)
        # score, items_a, items_b, cur_plot = result
        score = result.score_sum
        items_a = result.obj_a_locs
        items_b = result.obj_b_locs

        grid = np.zeros(grid_size, dtype=object)

        for square in unavailable_squares:
            grid[square] = -1

        def print_flower_layout(grid, object_a, object_b):
            for square in object_a:
                grid[square] = 'A'

            for square in object_b:
                grid[square] = 'B'

            # pp.pprint(grid, width=120, indent=4)
            print_array(grid)

            pass
        print("score: ", score)
        print()
        print_flower_layout(grid, items_a, items_b)
        print('---\n')

        if all:
            pass
        else:
            i += 1
            if(i == k):
                break

    pass

def solve(grid_size, unavailable_squares, algo="threaded_bruteforce", start_seed_location=(1, 0), start_move_type='A'):

    if algo == "threaded_bruteforce":
        results = algo_threaded_bruteforce(grid_size, unavailable_squares)

        # for result in results[:3]:
        #     print(result)

        print_top_k_results(results, grid_size, unavailable_squares)
        

    if algo == "greedy_forward":
        results = algo_greedy_forward_search(grid_size, unavailable_squares, start_seed_location, start_move_type)

    
    if algo == "greedy_forward_overlap":
        # prioritize overlapping flower a influence with flower b influence
        # metric: # of tiles overlapping
        # pick highest scoring from results with highest # of tiles overlapping

        results = algo_greedy_forward_search_v2(grid_size, unavailable_squares, start_seed_location, start_move_type)

    if algo == "greedy_forward_place_any":
        # prioritize overlapping flower a influence with flower b influence
        # metric: # of tiles overlapping
        # pick highest scoring from results with highest # of tiles overlapping

        results = algo_greedy_forward_search_v3(grid_size, unavailable_squares, start_seed_location, start_move_type)

    END_TIME = time.time()
    print("Completed in %0.3f seconds" %(END_TIME-START_TIME))
    print()
    return results
    pass
