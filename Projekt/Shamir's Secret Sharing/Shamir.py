import functools
import random
import math
import threading
from queue import Queue
from bisect import bisect
from itertools import combinations
from hashlib import sha256
class Shamir():
    @staticmethod
    def _eval_at(poly, x, prime):
        """Evaluates polynomial (coefficient tuple) at x.
        """
        accum = 0
        for coeff in reversed(poly):
            accum *= x
            accum += coeff
            accum %= prime
        return accum
    
    @staticmethod
    def _create_random_polynome(deg, prime):
        """Creates random int array representing coefficients of polynomial"""
        _RINT = functools.partial(random.SystemRandom().randint, 0)
        return [_RINT(prime - 1) for _ in range(deg)]

    @classmethod
    def _make_shares_from_block(cls, secret, minimum, shares_id, prime, poly = None):
        """
        Generates a random shamir pool, returns the share
        points.
        """
        if minimum > len(shares_id):
            raise ValueError("Pool secret would be irrecoverable.")
        if poly == None:
            poly = cls._create_random_polynome(minimum -1, prime)
        poly[0] = secret
        points = {key: cls._eval_at(poly, key, prime) for key in shares_id}
        return points

    @staticmethod
    def _extended_gcd(a, b):
        """
        Division in integers modulus p means finding the inverse of the
        denominator modulo p and then multiplying the numerator by this
        inverse (Note: inverse of A is B such that A*B % p == 1) this can
        be computed via extended Euclidean algorithm
        http://en.wikipedia.org/wiki/Modular_multiplicative_inverse#Computation
        """
        x = 0
        last_x = 1
        y = 1
        last_y = 0
        while b != 0:
            quot = a // b
            a, b = b, a % b
            x, last_x = last_x - quot * x, x
            y, last_y = last_y - quot * y, y
        return last_x, last_y


    @classmethod
    def _divmod(cls, num, den, p):
        """Compute num / den modulo prime p

        To explain what this means, the return value will be such that
        the following is true: den * _divmod(num, den, p) % p == num
        """
        inv, _ = cls._extended_gcd(den, p)
        return num * inv

    @classmethod
    def _lagrange_interpolate(cls, x, x_s, y_s, p):
        """
        Find the y-value for the given x, given n (x, y) points;
        k points will define a polynomial of up to kth order.
        """
        k = len(x_s)
        assert k == len(set(x_s)), "points must be distinct"
        def product_of_inputs(vals): 
            accum = 1
            for v in vals:
                accum *= v
            return accum
        nums = []
        dens = []
        for i in range(k):
            others = list(x_s)
            cur = others.pop(i)
            nums.append(product_of_inputs(x - o for o in others))
            dens.append(product_of_inputs(cur - o for o in others))
        den = product_of_inputs(dens)
        num = sum([cls._divmod(nums[i] * den * y_s[i] % p, dens[i], p)
                for i in range(k)])
        return (cls._divmod(num, den, p) + p) % p

    @staticmethod
    def _recover_secret_with_poly(x, y, poly, prime):
        """calculate the value of free coefficient known all other coeffitients and x and y values"""
        poly[0] = 0
        accum = 0
        for coeff in reversed(poly):
            accum *= x
            accum += coeff
            accum %= prime
        return (y - accum) % prime

    @staticmethod
    def _vieta_coef_from_root_mod(roots, p):
        """finite field vieta alghorithm for finding coeffitients from zeroes"""
        n = len(roots)
        coeff = [0]*(n+1)
        coeff[n] = 1
        for i in range(1, n + 1): 
            for j in range(n - i - 1, n): 
                coeff[j] = (coeff[j] + (((-1)%p * roots[i - 1])%p *
                                    coeff[j + 1]%p)%p)%p
        return coeff

    @classmethod
    def _recover_poly(cls, x_s, y_s, p):
        """recover polynomial from known points"""
        k = len(x_s)
        assert k == len(set(x_s)), "points must be distinct"
        def product_of_inputs(vals): 
            accum = 1
            for v in vals:
                accum *= v
            return accum
        temp_polys = [] 
        dens = []
        for i in range(k):
            others = list(x_s)
            cur = others.pop(i)
            poly = cls._vieta_coef_from_root_mod(others, p)
            temp_polys.append(poly)
            dens.append(product_of_inputs(cur - o for o in others))
        den = product_of_inputs(dens)
        polys=[]
        for i in range(len(temp_polys[0])):
            num = sum([cls._divmod(temp_polys[j][i] * den * y_s[j] % p, dens[j], p) for j in range(k)])
            polys.append((cls._divmod(num, den, p) + p) % p)
        return polys

    @classmethod
    def _recover_secret_from_block(cls, shares, prime, minimum, poly = None):
        """
        Recover the secret from share points
        (x, y points on the polynomial).
        """
        if len(shares) < minimum:
            raise ValueError("need at least %d shares" %(minimum))

        x_s, y_s = zip(*shares)
        if poly == None:
            return cls._lagrange_interpolate(0, x_s, y_s, prime)
        if poly == True:
            poly = cls._recover_poly(x_s, y_s, prime)
            return (poly, poly[0])
        return cls._recover_secret_with_poly(x_s[0], y_s[0], poly, prime)

    @classmethod
    def _recover_secret_from_block_and_check(cls, shares, prime, minimum):
        recovered_block = cls._recover_secret_from_block(shares, prime, minimum)
        shares_num = len(shares)
        if shares_num == minimum:
            return recovered_block, False, None

        combo_results =  {}
        for combination in combinations(shares, minimum):
            part_recovered = cls._recover_secret_from_block(combination, prime, minimum)
            comb_keys = set([s[0] for s in combination])
            result_keys = combo_results.get(part_recovered, comb_keys)
            combo_results[part_recovered] = result_keys.union(comb_keys)

        if len(set(combo_results.keys())) != 1:
            keys = set([s[0] for s in shares])
            if minimum == 2 and shares_num == 3:
                return None, True, None
            for result in combo_results:
                k = combo_results[result]
                if len(k) == shares_num - 1:
                    return result, True, keys.difference(k).pop()

            return None, True, None


        return recovered_block, False, None


    @staticmethod
    def _find_best_blocksize_and_prime(filesize):
        mersenne_pow = [1279, 2203, 2281, 3217, 4253, 4423, 9689, 9941, 11213, 19937, 21701, 23209, 44497, 86243, 110503, 132049, 216091]
        max_bytes = [int(x/8) for x in mersenne_pow]
        
        def __f(x):
            pol1 = [1.39940747e+03, 4.73619948e-02, 2.01488911e-07, -7.19564619e-12, 5.29118042e-17, -1.90632887e-22, 3.89610932e-28, -4.69345745e-34, 3.26747223e-40, -1.19762575e-46, 1.74280408e-53]
            pol2 = [ 1.11217329e+04, 4.92043883e-04, 5.76811194e-14, -1.84443738e-20, -2.51648545e-30, 6.77305131e-37, -3.07488779e-45, 6.33199593e-54, -6.93954744e-63, 3.93949306e-72, -9.13742915e-82]
            r = 0
            if x < 1000000:
                for j in range(len(pol1)):
                    r += pol1[j] * (x**j)
            elif x < 1000000000:
                for j in range(len(pol2)):
                    r += pol2[j] * (x**j)
            else:
                r = 216091
            return r

        approximated_blocksize = __f(filesize)

        pos = bisect(max_bytes, approximated_blocksize)
        if pos == 0:
            return (max_bytes[0], mersenne_pow[0])
        if pos == len(max_bytes):
            return (max_bytes[-1], mersenne_pow[-1])

        left = max_bytes[pos - 1]
        right = max_bytes[pos]
        if right - approximated_blocksize < approximated_blocksize - left:
            return (right, mersenne_pow[pos])
        else:
            return (left, mersenne_pow[pos - 1])

    @classmethod
    def make_shares(cls, secret, minimum_to_unlock, shares_id, reuse_polynomial = True):
        
        block_size, mersenne_pow = cls._find_best_blocksize_and_prime(len(secret))
        prime = 2 ** mersenne_pow - 1


        file_shares = {key: bytearray() for key in shares_id}
        if (reuse_polynomial):
            poly = cls._create_random_polynome(minimum_to_unlock, prime)
        else:
            poly = None

        secret_hash = sha256(secret).digest()
        hash_int = int.from_bytes(secret_hash, byteorder="little")
        hash_shares = cls._make_shares_from_block(hash_int, minimum_to_unlock, shares_id, prime, poly)
        for key in hash_shares.keys():
            file_shares[key]+=hash_shares[key].to_bytes(block_size+1, 'little')

        for i in range(int(len(secret)/block_size)+1):
            secret_block = int.from_bytes(secret[block_size*i:block_size*(i+1)], byteorder='little') 
            shares = cls._make_shares_from_block(secret_block, minimum_to_unlock, shares_id, prime, poly)
            for key in shares.keys():
                file_shares[key]+=shares[key].to_bytes(block_size+1, 'little')
        return file_shares
        
    @classmethod
    def recover_secret(cls, file_shares, original_size, minimum_to_unlock, reuse_polynomial = True):

        block_size, mersenne_pow = cls._find_best_blocksize_and_prime(original_size)
        prime = 2 ** mersenne_pow - 1
        poly = None

        def __get_int_array_from_bytes(byte_array, block_size, key):
            int_array = []
            block_n = math.ceil(len(byte_array)/(block_size+1))
            for i in range(block_n):
                int_array.append(int.from_bytes(byte_array[i*(block_size+1):(i+1)*(block_size+1)],'little'))
            return key, int_array
        
        int_files = {}
        threads = []
        que = Queue()
        for key in file_shares.keys():
            x = threading.Thread(target=lambda q, byte_array, blocksize, key:q.put(__get_int_array_from_bytes(byte_array, blocksize, key)), args=(que, file_shares[key], block_size, key, ))
            x.start()
            threads.append(x)
        for t in threads:
            t.join()
            key, int_array = que.get()
            int_files[key] = int_array


        if original_size % block_size == 0:
            int_file_length = original_size
        else:
            int_file_length = math.ceil(original_size/block_size) + 1
        corruption = False
        bad_key = []
        for k in int_files.copy():
            if len(int_files[k]) != int_file_length:
                bad_key.append(k)
                del int_files[k]        
        
        recovered = bytearray()
        remaining= original_size
        for i in range(int_file_length):
            shares =[(key, int_files[key][i]) for key in int_files.keys()]
            if i == 0:
                secret_hash_int, _corruption, _bad_key = cls._recover_secret_from_block_and_check(shares, prime, minimum_to_unlock)
                corruption = corruption or _corruption
                if secret_hash_int == None:
                    return secret_hash_int, corruption, bad_key
                secret_hash = secret_hash_int.to_bytes(32, byteorder='little')
                if _corruption:
                    del int_files[_bad_key]
                    if _bad_key != None:
                        bad_key.append(_bad_key)
                continue
            if reuse_polynomial:
                if poly == None:
                    poly, recovered_int = cls._recover_secret_from_block(shares, prime, minimum_to_unlock, True)
                    recovered += recovered_int.to_bytes(min(remaining, block_size), byteorder='little')
                else:
                    recovered += cls._recover_secret_from_block(shares, prime, minimum_to_unlock, poly).to_bytes(min(remaining, block_size), byteorder='little')                            
            else:
                recovered += cls._recover_secret_from_block(shares, prime, minimum_to_unlock).to_bytes(min(remaining, block_size), byteorder='little')
            remaining -= block_size
        
        new_hash = sha256(recovered).digest()
        if secret_hash != new_hash:
            return None, True, None

        if len(bad_key) == 1:
            bad_key = bad_key[0]
        return recovered, corruption, bad_key